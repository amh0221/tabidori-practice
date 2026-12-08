"""검증 엔진만 따로 — DB · 외부 API 없이 돈다."""

import datetime as dt

from app.domains.verify import engine
from tabidori_contracts.spots import OpeningHours

DATE = dt.date(2026, 12, 23)  # 수요일 (weekday 2)
EVERYDAY = [0, 1, 2, 3, 4, 5, 6]


def hours(open_t: str, close_t: str, dows: list[int] = EVERYDAY) -> list[OpeningHours]:
    return [
        OpeningHours(
            start_md="01-01",
            end_md="12-31",
            dows=dows,
            open_time=dt.time.fromisoformat(open_t),
            close_time=dt.time.fromisoformat(close_t),
        )
    ]


def fixed(minutes: dict[str, int]) -> engine.TravelFn:
    return lambda a, b, mode: (minutes[mode], False)


def run(order, end_time=None, allowed=("walk", "transit"), travel=None, **kw):
    travel = travel or fixed({"walk": 10, "transit": 20, "car": 15})
    return engine.simulate("mine", order, DATE, dt.time(9), end_time, list(allowed), travel, **kw)


def test_도착_출발_시각을_차례로_계산한다():
    order = [engine.Place("a", "A", dwell_min=60), engine.Place("b", "B", dwell_min=30)]
    p = run(order)
    assert [(s.arrive_at, s.leave_at) for s in p.stops] == [
        (dt.time(9), dt.time(10)),
        (dt.time(10, 10), dt.time(10, 40)),
    ]
    assert p.legs[0].mode == "walk"  # 15분 이하라 도보
    assert p.violations == []


def test_정기휴무_요일이면_closed_day():
    order = [engine.Place("a", "A", hours=hours("09:00", "17:00", dows=[0, 1]))]
    assert [v.type for v in run(order).violations] == ["closed_day"]


def test_닫은_뒤_도착하면_after_closing():
    order = [
        engine.Place("a", "A", dwell_min=480),
        engine.Place("b", "B", hours=hours("09:00", "16:00")),
    ]
    assert [v.type for v in run(order).violations] == ["after_closing"]


def test_열기_전에_도착하면_기다린다():
    order = [engine.Place("a", "A", hours=hours("10:00", "17:00"), dwell_min=30)]
    stop = run(order).stops[0]
    assert stop.wait_min == 60 and stop.leave_at == dt.time(10, 30)


def test_마감_시각을_넘기면_over_end_time():
    order = [engine.Place("a", "A", dwell_min=600)]
    v = run(order, end_time=dt.time(18)).violations
    assert v[0].type == "over_end_time" and "60분" in v[0].message


def test_비_오는_날_실외면_rain_outdoor():
    order = [engine.Place("a", "A", outdoor=True)]
    assert [v.type for v in run(order, rain=True).violations] == ["rain_outdoor"]


def test_직접_고른_이동수단이_있으면_그것을_쓴다():
    order = [engine.Place("a", "A", mode_to_next="transit"), engine.Place("b", "B")]
    assert run(order).legs[0].mode == "transit"


def test_도보가_15분을_넘으면_가장_빠른_수단():
    order = [engine.Place("a", "A"), engine.Place("b", "B")]
    p = run(order, travel=fixed({"walk": 40, "transit": 25}))
    assert p.legs[0].mode == "transit" and p.legs[0].minutes == 25


def test_좌표가_없으면_어림값을_쓴다():
    a, b = engine.Place("a", "A"), engine.Place("b", "B")
    assert engine.estimate_minutes(a, b, "walk") == (engine.FALLBACK_MOVE_MIN, True)


def test_A는_가까운_곳부터_B는_일찍_닫는_곳부터():
    start = engine.Place("s", "S", 35.0, 135.0)
    far = engine.Place("far", "Far", 35.5, 135.5, hours=hours("09:00", "15:00"))
    near = engine.Place("near", "Near", 35.01, 135.01)
    pats = engine.patterns(
        [start, far, near],
        DATE,
        dt.time(9),
        None,
        ["walk", "transit"],
        engine.estimate_minutes,
    )
    orders = {p.kind: [s.place_id for s in p.stops] for p in pats}
    assert orders["mine"] == ["s", "far", "near"]
    assert orders["A"] == ["s", "near", "far"]
    assert orders["B"] == ["far", "s", "near"]
