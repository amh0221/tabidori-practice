"""검증 엔진. DB · 외부 API 를 모르는 순수 계산이라 테스트로 바로 확인할 수 있다.

순서 하나를 받아 도착 · 출발 시각을 차례로 계산하고 하드 제약 4가지를 판정한다(DB 명세의 rule).
- closed_day    그날 영업시간 줄이 없음(정기휴무)
- after_close   입관 마감(닫기 30분 전) 이후 도착, 또는 머무는 동안 닫힘
- over_time     마지막 스팟을 떠나는 시각이 마감 시각을 넘김
- rain_outdoor  비 올 확률 70% 이상인 날 실외 스팟

대안 순서는 어림 이동시간으로 모든 순서(7곳이면 5,040가지)를 돌려 제약 4개를 다 지키는 것만 고른다.
"""

import datetime as dt
import itertools
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from app.core.korean import josa
from tabidori_contracts.spots import OpeningHours
from tabidori_contracts.verify import Leg, Pattern, Stop, Violation

DEFAULT_DWELL_MIN = 60
WALK_PREFERRED_MAX_MIN = 15  # 이 시간 이하면 도보를 먼저 고른다
FALLBACK_MOVE_MIN = 20  # 좌표를 모를 때 어림하는 이동시간
LAST_ENTRY_MIN = 30  # 닫기 30분 전이 입관 마감
MAX_SEARCH_SPOTS = 7  # 8곳 이상이면 순서를 다 돌리지 않는다(8! = 40,320)
SHOW_IF_SAVES_MIN = 10  # 내 순서에 위반이 없으면 이동이 이만큼 줄 때만 대안을 보여 준다
LONG_MOVE_MIN = 40  # 병목 문구에 쓰는 「긴 이동」


@dataclass
class Place:
    place_id: str
    name: str
    latitude: float | None = None
    longitude: float | None = None
    dwell_min: int = DEFAULT_DWELL_MIN
    hours: list[OpeningHours] = field(default_factory=list)
    outdoor: bool = False
    mode_to_next: str | None = None


# (출발지, 도착지, 이동수단, 출발 시각) → (분, 어림값인가)
TravelFn = Callable[[Place, Place, str, dt.datetime], tuple[int, bool]]


def estimate_minutes(
    a: Place, b: Place, mode: str, _depart: dt.datetime | None = None
) -> tuple[int, bool]:
    """경로 API 없이 직선거리로 어림한다. 길이 굽어 있어 1.3배를 곱한다."""
    if None in (a.latitude, a.longitude, b.latitude, b.longitude):
        return FALLBACK_MOVE_MIN, True
    km = distance_km(a, b) * 1.3
    speed, extra = {"walk": (4.5, 0), "car": (30, 5), "transit": (20, 8)}[mode]
    return max(1, math.ceil(km / speed * 60 + extra)), True


def distance_km(a: Place, b: Place) -> float:
    if None in (a.latitude, a.longitude, b.latitude, b.longitude):
        return float("inf")
    lat1, lng1, lat2, lng2 = map(math.radians, (a.latitude, a.longitude, b.latitude, b.longitude))  # type: ignore[arg-type]
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 6371 * 2 * math.asin(math.sqrt(h))


def _in_period(md: str, start: str, end: str) -> bool:
    # 시작 > 끝이면 해를 넘기는 기간(예: 11-01 ~ 02-28)
    return start <= md <= end if start <= end else md >= start or md <= end


def hours_on(place: Place, date: dt.date) -> tuple[dt.time, dt.time] | None | bool:
    """그날 여는 시각 · 닫는 시각. 영업시간을 모르면 True(판정하지 않음), 쉬는 날이면 None.
    점심 휴식처럼 한 날에 여러 줄이면 가장 이른 여는 시각 ~ 가장 늦은 닫는 시각으로 본다."""
    if not place.hours:
        return True
    md = date.strftime("%m-%d")
    today = [
        (h.open_time, h.close_time)
        for h in place.hours
        if _in_period(md, h.start_md, h.end_md) and date.weekday() in h.dows
    ]
    if not today:
        return None
    return min(o for o, _ in today), max(c for _, c in today)


def choose_mode(
    a: Place,
    b: Place,
    allowed: list[str],
    travel: TravelFn,
    depart: dt.datetime,
    preferred: str | None,
) -> tuple[str, int, bool]:
    """직접 고른 이동수단이 있으면 그것, 없으면 15분 이하 도보 → 가장 빠른 수단."""
    if preferred in allowed:
        return (preferred, *travel(a, b, preferred, depart))  # type: ignore[return-value]
    options = {m: travel(a, b, m, depart) for m in allowed}
    if "walk" in options and options["walk"][0] <= WALK_PREFERRED_MAX_MIN:
        return ("walk", *options["walk"])
    mode = min(options, key=lambda m: options[m][0])
    return (mode, *options[mode])


def _hm(t: dt.time) -> str:
    return t.strftime("%H:%M")


def _is(name: str) -> str:
    return name + josa(name, "은", "는")


@dataclass
class Run:
    """순서 하나를 돌린 결과. slack_min 은 가장 빠듯한 곳이 문 닫기까지 남긴 시간(분)."""

    pattern: Pattern
    slack_min: float


def simulate(
    kind: str,
    order: Sequence[Place],
    date: dt.date,
    start_time: dt.time,
    end_time: dt.time | None,
    allowed: list[str],
    travel: TravelFn,
    *,
    rain: bool = False,
    use_preferred_modes: bool = True,
) -> Run:
    stops: list[Stop] = []
    legs: list[Leg] = []
    violations: list[Violation] = []
    slack = math.inf
    clock = dt.datetime.combine(date, start_time)
    for i, place in enumerate(order):
        arrive = clock
        wait = 0
        hours = hours_on(place, date)
        close_at = None
        if hours is None:
            violations.append(
                Violation(
                    place_id=place.place_id,
                    rule="closed_day",
                    detail=f"{_is(place.name)} 이날 쉬는 날이에요",
                )
            )
        elif isinstance(hours, tuple):
            open_t, close_t = hours
            close_at = dt.datetime.combine(date, close_t)
            if arrive < dt.datetime.combine(date, open_t):
                opened = dt.datetime.combine(date, open_t)
                wait = int((opened - arrive).total_seconds() // 60)
                clock = opened
        leave = clock + dt.timedelta(minutes=place.dwell_min)
        if close_at is not None:
            last_entry = close_at - dt.timedelta(minutes=LAST_ENTRY_MIN)
            if arrive >= last_entry:  # 입관 마감 시각 딱 맞춰 도착해도 못 들어간다
                violations.append(
                    Violation(
                        place_id=place.place_id,
                        rule="after_close",
                        detail=(f"{place.name} 입관 마감({_hm(last_entry.time())}) 뒤에 도착해요"),
                    )
                )
            elif leave > close_at:
                violations.append(
                    Violation(
                        place_id=place.place_id,
                        rule="after_close",
                        detail=(f"{place.name}에 머무는 동안 문을 닫아요({_hm(close_at.time())})"),
                    )
                )
            slack = min(slack, (close_at - leave).total_seconds() / 60)
        if rain and place.outdoor:
            violations.append(
                Violation(
                    place_id=place.place_id,
                    rule="rain_outdoor",
                    detail=f"비 소식이 있는데 {_is(place.name)} 실외예요",
                )
            )
        stops.append(
            Stop(
                place_id=place.place_id,
                name=place.name,
                arrive_at=arrive.time(),
                wait_min=wait,
                leave_at=leave.time(),
                dwell_min=place.dwell_min,
            )
        )
        clock = leave
        if i + 1 < len(order):
            nxt = order[i + 1]
            preferred = place.mode_to_next if use_preferred_modes else None
            mode, minutes, estimated = choose_mode(place, nxt, allowed, travel, clock, preferred)
            legs.append(
                Leg(
                    from_place_id=place.place_id,
                    to_place_id=nxt.place_id,
                    mode=mode,  # type: ignore[arg-type]
                    minutes=minutes,
                    estimated=estimated,
                )
            )
            clock += dt.timedelta(minutes=minutes)
    end_at = stops[-1].leave_at if stops else start_time
    if end_time is not None:
        limit = dt.datetime.combine(date, end_time)
        if clock > limit:  # 마지막 스팟 뒤에는 이동이 없으니 clock = 마지막 출발 시각
            over = int((clock - limit).total_seconds() // 60)
            violations.append(
                Violation(rule="over_time", detail=f"마감 시각({_hm(end_time)})을 {over}분 넘겨요")
            )
    pattern = Pattern(
        kind=kind,  # type: ignore[arg-type]
        stops=stops,
        legs=legs,
        violations=violations,
        total_move_min=sum(leg.minutes for leg in legs),
        end_at=end_at,
    )
    return Run(pattern, slack)


@dataclass
class Search:
    """어림 이동시간으로 모든 순서를 돌려 본 결과."""

    fastest: list[Place] | None  # 제약을 다 지키는 순서 중 이동 최소
    roomiest: list[Place] | None  # 그중 가장 빠듯한 곳의 여유가 최대(fastest 와 같으면 None)
    any_feasible: bool
    searched: bool  # 8곳 이상이면 False(찾지 않음)


def search(
    order: Sequence[Place],
    date: dt.date,
    start_time: dt.time,
    end_time: dt.time | None,
    allowed: list[str],
    *,
    rain: bool = False,
) -> Search:
    if len(order) > MAX_SEARCH_SPOTS:
        return Search(None, None, any_feasible=False, searched=False)
    best_fast: tuple[int, list[Place]] | None = None
    best_room: tuple[float, int, list[Place]] | None = None
    for perm in itertools.permutations(order):
        run = simulate(
            "fastest", perm, date, start_time, end_time, allowed, estimate_minutes,
            rain=rain, use_preferred_modes=False,
        )  # fmt: skip
        if run.pattern.violations:
            continue
        move = run.pattern.total_move_min
        if best_fast is None or move < best_fast[0]:
            best_fast = (move, list(perm))
        # 여유가 같으면 이동이 짧은 쪽
        if best_room is None or (run.slack_min, -move) > (best_room[0], -best_room[1]):
            best_room = (run.slack_min, move, list(perm))
    if best_fast is None:
        return Search(None, None, any_feasible=False, searched=True)
    room = best_room[2] if best_room is not None else None
    if room is not None and _ids(room) == _ids(best_fast[1]):
        room = None
    return Search(best_fast[1], room, any_feasible=True, searched=True)


def _ids(order: Sequence[Place]) -> list[str]:
    return [p.place_id for p in order]


def worth_showing(mine: Pattern, alt: Pattern) -> bool:
    """내 순서와 다르고, 내 순서에 위반이 있거나 이동이 10분 이상 줄 때만."""
    if [s.place_id for s in alt.stops] == [s.place_id for s in mine.stops]:
        return False
    return bool(mine.violations) or mine.total_move_min - alt.total_move_min >= SHOW_IF_SAVES_MIN


def unfixable(order: Sequence[Place], date: dt.date, *, rain: bool) -> list[Place]:
    """순서를 바꿔도 못 고치는 곳: 그날 쉬는 곳 · 비 오는 날 실외."""
    return [p for p in order if hours_on(p, date) is None or (rain and p.outdoor)]


def bottleneck_text(mine: Pattern, names: dict[str, str]) -> str | None:
    if mine.violations:
        return mine.violations[0].detail
    if mine.legs:
        longest = max(mine.legs, key=lambda leg: leg.minutes)
        if longest.minutes >= LONG_MOVE_MIN:
            a = names.get(longest.from_place_id, longest.from_place_id)
            b = names.get(longest.to_place_id, longest.to_place_id)
            return f"{a} → {b} 이동이 {longest.minutes}분이에요"
    return None
