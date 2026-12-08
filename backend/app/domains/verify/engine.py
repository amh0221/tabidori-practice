"""검증 엔진. DB · 외부 API 를 모르는 순수 계산이라 테스트로 바로 확인할 수 있다.

순서 하나를 받아 도착 · 출발 시각을 차례로 계산하고 하드 제약 4가지를 판정한다.
- closed_day     그날 영업시간 줄이 없음(정기휴무)
- after_closing  닫는 시각 이후 도착
- over_end_time  마지막 스팟을 떠나는 시각이 마감 시각을 넘김
- rain_outdoor   비 올 확률이 높은 날 실외 스팟
"""

import datetime as dt
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from tabidori_contracts.spots import OpeningHours
from tabidori_contracts.verify import Leg, Pattern, Stop, Violation

DEFAULT_DWELL_MIN = 60
WALK_PREFERRED_MAX_MIN = 15  # 이 시간 이하면 도보를 먼저 고른다
FALLBACK_MOVE_MIN = 20  # 좌표를 모를 때 어림하는 이동시간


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


# (출발, 도착, 이동수단) → (분, 어림값인가)
TravelFn = Callable[[Place, Place, str], tuple[int, bool]]


def estimate_minutes(a: Place, b: Place, mode: str) -> tuple[int, bool]:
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
    """그날 여는 시각 · 닫는 시각. 영업시간을 모르면 True(판정하지 않음), 쉬는 날이면 None."""
    if not place.hours:
        return True
    md = date.strftime("%m-%d")
    for h in place.hours:
        if _in_period(md, h.start_md, h.end_md) and date.weekday() in h.dows:
            return h.open_time, h.close_time
    return None


def choose_mode(
    a: Place, b: Place, allowed: list[str], travel: TravelFn, preferred: str | None
) -> tuple[str, int, bool]:
    """직접 고른 이동수단이 있으면 그것, 없으면 15분 이하 도보 → 가장 빠른 수단."""
    if preferred in allowed:
        return (preferred, *travel(a, b, preferred))  # type: ignore[return-value]
    options = {m: travel(a, b, m) for m in allowed}
    if "walk" in options and options["walk"][0] <= WALK_PREFERRED_MAX_MIN:
        return ("walk", *options["walk"])
    mode = min(options, key=lambda m: options[m][0])
    return (mode, *options[mode])


def _hm(t: dt.time) -> str:
    return t.strftime("%H:%M")


def simulate(
    kind: str,
    order: list[Place],
    date: dt.date,
    start_time: dt.time,
    end_time: dt.time | None,
    allowed: list[str],
    travel: TravelFn,
    *,
    rain: bool = False,
    use_preferred_modes: bool = True,
) -> Pattern:
    stops: list[Stop] = []
    legs: list[Leg] = []
    violations: list[Violation] = []
    clock = dt.datetime.combine(date, start_time)
    for i, place in enumerate(order):
        arrive = clock
        wait = 0
        hours = hours_on(place, date)
        if hours is None:
            violations.append(
                Violation(
                    type="closed_day",
                    place_id=place.place_id,
                    message=f"{place.name}은(는) 이날 쉬는 날이에요",
                )
            )
        elif isinstance(hours, tuple):
            open_t, close_t = hours
            if arrive.date() > date or arrive.time() >= close_t:
                violations.append(
                    Violation(
                        type="after_closing",
                        place_id=place.place_id,
                        message=f"{place.name} 문 닫는 시각({_hm(close_t)}) 뒤에 도착해요",
                    )
                )
            elif arrive.time() < open_t:
                opened = dt.datetime.combine(date, open_t)
                wait = int((opened - arrive).total_seconds() // 60)
                clock = opened
        if rain and place.outdoor:
            violations.append(
                Violation(
                    type="rain_outdoor",
                    place_id=place.place_id,
                    message=f"비 소식이 있는데 {place.name}은(는) 실외예요",
                )
            )
        leave = clock + dt.timedelta(minutes=place.dwell_min)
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
            mode, minutes, estimated = choose_mode(place, nxt, allowed, travel, preferred)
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
        last_leave = clock  # 마지막 스팟 뒤에는 이동이 없으니 clock = 마지막 출발 시각
        if last_leave > limit:
            over = int((last_leave - limit).total_seconds() // 60)
            violations.append(
                Violation(
                    type="over_end_time",
                    message=f"마감 시각({_hm(end_time)})을 {over}분 넘겨요",
                )
            )
    return Pattern(
        kind=kind,  # type: ignore[arg-type]
        stops=stops,
        legs=legs,
        violations=violations,
        total_move_min=sum(leg.minutes for leg in legs),
        end_at=end_at,
    )


def nearest_first(order: list[Place]) -> list[Place]:
    """A: 첫 스팟에서 시작해 가장 가까운 곳을 차례로."""
    if len(order) < 3:
        return list(order)
    rest = list(order[1:])
    path = [order[0]]
    while rest:
        nxt = min(rest, key=lambda p: distance_km(path[-1], p))
        rest.remove(nxt)
        path.append(nxt)
    return path


def closing_first(order: list[Place], date: dt.date) -> list[Place]:
    """B: 일찍 닫는 곳부터. 영업시간을 모르는 곳은 뒤로."""

    def key(p: Place) -> dt.time:
        h = hours_on(p, date)
        return h[1] if isinstance(h, tuple) else dt.time(23, 59)

    return sorted(order, key=key)


def patterns(
    order: list[Place],
    date: dt.date,
    start_time: dt.time,
    end_time: dt.time | None,
    allowed: list[str],
    travel: TravelFn,
    *,
    rain: bool = False,
) -> list[Pattern]:
    """mine(내 순서)은 항상, A · B 는 순서가 다를 때만."""
    out = [simulate("mine", order, date, start_time, end_time, allowed, travel, rain=rain)]
    seen = [[p.place_id for p in order]]
    for kind, alt in (("A", nearest_first(order)), ("B", closing_first(order, date))):
        ids = [p.place_id for p in alt]
        if ids in seen:
            continue
        seen.append(ids)
        out.append(
            simulate(
                kind,
                alt,
                date,
                start_time,
                end_time,
                allowed,
                travel,
                rain=rain,
                use_preferred_modes=False,
            )
        )
    return out


def bottleneck(pattern: Pattern) -> str | None:
    if pattern.violations:
        return pattern.violations[0].message
    if pattern.legs:
        longest = max(pattern.legs, key=lambda leg: leg.minutes)
        if longest.minutes >= 40:
            return (
                f"{longest.from_place_id} → {longest.to_place_id} 이동이 {longest.minutes}분이에요"
            )
    return None
