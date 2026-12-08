"""검증 · 확정. 장소 정보를 모아 검증 엔진을 돌리고, 결과를 30분 보관한다."""

import datetime as dt
import logging
import uuid
from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.core.errors import Conflict
from app.core.korean import josa
from app.domains.spots import service as spots_service
from app.domains.spots.clients import PlacesClient
from app.domains.tray import service as tray_service
from app.domains.verify import engine
from app.domains.verify.clients import TravelClients
from app.domains.verify.models import SessionCache
from tabidori_contracts.spots import OpeningHours
from tabidori_contracts.verify import DropSuggestion, VerifyResult

log = logging.getLogger(__name__)
CACHE_KEY = "verify_result"
KEEP_MINUTES = 30  # 이동시간은 약관상 30분만 보관한다


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _details(db: Session, plan_id: uuid.UUID, place_id: str, client: PlacesClient) -> dict:
    """큐레이션 밖 장소의 좌표 · 영업시간. Places 상세를 30분만 보관해 다시 검증할 때 쓴다."""
    key = f"place:{place_id}"
    row = db.get(SessionCache, (plan_id, key))
    if row is not None and row.expires_at > _now():
        return row.value
    found = client.details(place_id) if client.enabled else None
    value = {
        "latitude": found.latitude if found else None,
        "longitude": found.longitude if found else None,
        "hours": [h.model_dump(mode="json") for h in found.hours] if found else [],
    }
    if found is not None:
        _keep(db, plan_id, key, value)
    return value


def _places(db: Session, plan: Any, places_client: PlacesClient) -> list[engine.Place]:
    rows = tray_service.rows(db, plan.plan_id)
    infos = spots_service.spot_infos(db, [r.place_id for r in rows])
    out = []
    for r in rows:
        info = infos[r.place_id]
        lat, lng, hours = info.latitude, info.longitude, info.hours
        if not info.is_curated:
            # 큐레이션 밖 장소는 좌표 · 영업시간을 저장하지 않아 Places 에 묻는다
            d = _details(db, plan.plan_id, r.place_id, places_client)
            lat, lng = d["latitude"], d["longitude"]
            hours = [OpeningHours.model_validate(h) for h in d["hours"]]
        out.append(
            engine.Place(
                place_id=r.place_id,
                name=info.name,
                latitude=lat,
                longitude=lng,
                dwell_min=r.dwell_min or info.dwell_min or engine.DEFAULT_DWELL_MIN,
                hours=hours,
                outdoor=info.outdoor,
                mode_to_next=r.mode_to_next,
            )
        )
    return out


def _travel_fn(clients: TravelClients) -> engine.TravelFn:
    """실제 경로 API. 순서 찾기는 어림값으로 하고,
    보여 줄 순서의 인접 구간만 이걸로 다시 계산한다."""
    memo: dict[tuple[str, str, str, dt.datetime], tuple[int, bool]] = {}

    def travel(
        a: engine.Place, b: engine.Place, mode: str, depart: dt.datetime
    ) -> tuple[int, bool]:
        # 전철은 출발 시각마다 결과가 달라 시각까지 묶어 기억한다
        key = (a.place_id, b.place_id, mode, depart if mode == "transit" else dt.datetime.min)
        if key in memo:
            return memo[key]
        minutes = None
        try:
            if mode == "transit":
                minutes = clients.navitime.minutes(a, b, depart)
            else:
                minutes = clients.routes.minutes(a, b, mode)
        except Exception:  # noqa: BLE001 — 외부 API 가 실패해도 검증은 어림값으로 끝낸다
            log.warning(
                "이동시간 API 실패, 어림값 사용: %s → %s (%s)", a.place_id, b.place_id, mode
            )
        memo[key] = (minutes, False) if minutes is not None else engine.estimate_minutes(a, b, mode)
        return memo[key]

    return travel


def _rain(clients: TravelClients, places: list[engine.Place], date: dt.date) -> bool:
    first = next((p for p in places if p.latitude is not None), None)
    if first is None or not any(p.outdoor for p in places):
        return False
    try:
        return clients.weather.rain_likely(first.latitude, first.longitude, date)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001
        log.warning("날씨를 못 가져옴")
        return False


def compute(
    db: Session,
    plan: Any,
    clients: TravelClients,
    places_client: PlacesClient,
) -> VerifyResult:
    places = _places(db, plan, places_client)
    rain = _rain(clients, places, plan.date)
    real = _travel_fn(clients)
    allowed = list(plan.allowed_modes)

    def run(kind: str, order: list[engine.Place], mine: bool = False) -> engine.Run:
        return engine.simulate(
            kind, order, plan.date, plan.start_time, plan.end_time, allowed, real,
            rain=rain, use_preferred_modes=mine,
        )  # fmt: skip

    def find(order: list[engine.Place]) -> engine.Search:
        return engine.search(order, plan.date, plan.start_time, plan.end_time, allowed, rain=rain)

    mine = run("mine", places, mine=True).pattern
    patterns = [mine]
    found = find(places)
    # 어림값으로 고른 순서를 실제 이동시간으로 다시 돌려, 그래도 다 지키는 것만 보여 준다
    for kind, order in (("fastest", found.fastest), ("roomiest", found.roomiest)):
        if order is None:
            continue
        alt = run(kind, order).pattern
        if not alt.violations and engine.worth_showing(mine, alt):
            patterns.append(alt)
    # 지킬 수 있는 순서 = 내 순서가 다 지키거나, 실제 이동시간으로도 다 지키는 대안이 있음
    # (어림값으로는 됐는데 실제로는 안 되는 순서는 치지 않는다. 8곳 이상은 대안을 찾지 않는다)
    keeps_all = not mine.violations or len(patterns) > 1

    names = {p.place_id: p.name for p in places}
    drop = None
    if not keeps_all:
        drop = _drop_suggestion(places, plan.date, rain, run, find, names)
    return VerifyResult(
        plan_id=plan.plan_id,
        verified_at=_now(),
        tray_version=plan.tray_version,
        patterns=patterns,
        has_bottleneck=not keeps_all,
        searched_orders=found.searched,
        bottleneck=engine.bottleneck_text(mine, names),
        drop_suggestion=drop,
    )


def _drop_suggestion(
    places: list[engine.Place],
    date: dt.date,
    rain: bool,
    run: Callable[[str, list[engine.Place]], engine.Run],
    find: Callable[[list[engine.Place]], engine.Search],
    names: dict[str, str],
) -> DropSuggestion | None:
    """휴관일 · 비 오는 날 실외처럼 순서로 못 고치는 곳을 빼고 다시 찾는다."""
    drop = engine.unfixable(places, date, rain=rain)
    rest = [p for p in places if p not in drop]
    if not drop or not rest:
        return None
    order = find(rest).fastest
    if order is None:
        return None
    pattern = run("fastest", order).pattern
    if pattern.violations:
        return None
    dropped = " · ".join(names[p.place_id] for p in drop)
    return DropSuggestion(
        dropped_place_ids=[p.place_id for p in drop],
        message=f"{dropped}{josa(dropped, '을', '를')} 빼면 이 순서로 돼요",
        pattern=pattern,
    )


def save(db: Session, result: VerifyResult) -> None:
    _keep(db, result.plan_id, CACHE_KEY, result.model_dump(mode="json"))


def _keep(db: Session, plan_id: uuid.UUID, key: str, value: dict) -> None:
    """30분 보관(session_cache). 같은 키가 있으면 덮어쓴다."""
    stmt = insert(SessionCache).values(
        plan_id=plan_id,
        key=key,
        value=value,
        expires_at=_now() + dt.timedelta(minutes=KEEP_MINUTES),
    )
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=["plan_id", "key"],
            set_={"value": stmt.excluded.value, "expires_at": stmt.excluded.expires_at},
        )
    )


def cached(db: Session, plan_id: uuid.UUID) -> VerifyResult | None:
    row = db.get(SessionCache, (plan_id, CACHE_KEY))
    if row is None or row.expires_at <= _now():
        return None
    return VerifyResult.model_validate(row.value)


def result(
    db: Session,
    plan: Any,
    clients: TravelClients,
    places_client: PlacesClient,
) -> VerifyResult:
    if plan.verified_at is None or plan.verified_tray_version is None:
        raise Conflict("아직 검증하지 않았어요")
    hit = cached(db, plan.plan_id)
    if hit is not None and hit.tray_version == plan.verified_tray_version:
        return hit
    if plan.tray_version != plan.verified_tray_version:
        raise Conflict("검증한 뒤에 트레이가 바뀌었어요 — 다시 검증해 주세요")
    # 30분이 지나 이동시간을 버렸으면 같은 트레이로 다시 계산한다
    fresh = compute(db, plan, clients, places_client)
    save(db, fresh)
    db.commit()
    return fresh


def forget(db: Session, plan_id: uuid.UUID) -> None:
    db.execute(delete(SessionCache).where(SessionCache.plan_id == plan_id))


def calendar_url(plan: Any, res: VerifyResult | None) -> str:
    """Google 캘린더에 일정을 넣는 링크(로그인한 계정의 캘린더 화면이 열린다)."""
    date = plan.date or get_today()  # 서버 시간대가 아니라 한국 날짜
    start = dt.datetime.combine(date, plan.start_time)
    end = start + dt.timedelta(hours=8)
    details = "타비도리에서 만든 일정"
    if res is not None and res.patterns and res.patterns[0].stops:
        mine = res.patterns[0]
        end = dt.datetime.combine(date, mine.end_at)
        details = "\n".join(
            f"{s.arrive_at.strftime('%H:%M')} {s.name} ({s.dwell_min}분)" for s in mine.stops
        )
    fmt = "%Y%m%dT%H%M%S"
    query = {
        "action": "TEMPLATE",
        "text": "타비도리 여행 일정",
        "dates": f"{start.strftime(fmt)}/{end.strftime(fmt)}",
        "ctz": "Asia/Tokyo",
        "details": details,
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(query)
