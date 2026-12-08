"""검증 · 확정. 장소 정보를 모아 검증 엔진을 돌리고, 결과를 30분 보관한다."""

import datetime as dt
import logging
import uuid
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import Conflict
from app.domains.spots import service as spots_service
from app.domains.spots.clients import PlacesClient
from app.domains.tray import service as tray_service
from app.domains.verify import engine
from app.domains.verify.clients import TravelClients
from app.domains.verify.models import SessionCache
from tabidori_contracts.verify import VerifyResult

log = logging.getLogger(__name__)
CACHE_KEY = "verify_result"
KEEP_MINUTES = 30  # 이동시간은 약관상 30분만 보관한다


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _places(db: Session, plan: Any, places_client: PlacesClient) -> list[engine.Place]:
    rows = tray_service.rows(db, plan.plan_id)
    infos = spots_service.spot_infos(db, [r.place_id for r in rows])
    out = []
    for r in rows:
        info = infos[r.place_id]
        lat, lng = info.latitude, info.longitude
        if lat is None and places_client.enabled:
            # 큐레이션 밖 장소는 좌표를 저장하지 않아 그때그때 묻는다
            try:
                loc = places_client.location(r.place_id)
                lat, lng = loc if loc else (None, None)
            except Exception:  # noqa: BLE001 — 좌표를 못 얻으면 어림값으로 간다
                log.warning("장소 좌표를 못 가져옴: %s", r.place_id)
        out.append(
            engine.Place(
                place_id=r.place_id,
                name=info.name,
                latitude=lat,
                longitude=lng,
                dwell_min=r.dwell_min or info.dwell_min or engine.DEFAULT_DWELL_MIN,
                hours=info.hours,
                outdoor=info.outdoor,
                mode_to_next=r.mode_to_next,
            )
        )
    return out


def _travel_fn(db: Session, clients: TravelClients, date: dt.date) -> engine.TravelFn:
    memo: dict[tuple[str, str, str], tuple[int, bool]] = {}

    def travel(a: engine.Place, b: engine.Place, mode: str) -> tuple[int, bool]:
        key = (a.place_id, b.place_id, mode)
        if key in memo:
            return memo[key]
        minutes = None
        try:
            if mode == "transit":
                minutes = clients.navitime.minutes(a, b, dt.datetime.combine(date, dt.time(10)))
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
    pats = engine.patterns(
        places,
        plan.date,
        plan.start_time,
        plan.end_time,
        list(plan.allowed_modes),
        _travel_fn(db, clients, plan.date),
        rain=_rain(clients, places, plan.date),
    )
    return VerifyResult(
        plan_id=plan.plan_id,
        verified_at=_now(),
        tray_version=plan.tray_version,
        patterns=pats,
        bottleneck=engine.bottleneck(pats[0]),
    )


def save(db: Session, result: VerifyResult) -> None:
    stmt = insert(SessionCache).values(
        plan_id=result.plan_id,
        key=CACHE_KEY,
        value=result.model_dump(mode="json"),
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
    date = plan.date or dt.date.today()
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
