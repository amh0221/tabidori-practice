"""검증 엔진만 따로 — DB · 외부 API 없이 돈다."""

import datetime as dt

from app.domains.spots.clients import opening_hours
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
    return lambda a, b, mode, depart: (minutes[mode], False)


def run(order, end_time=None, allowed=("walk", "transit"), travel=None, **kw):
    travel = travel or fixed({"walk": 10, "transit": 20, "car": 15})
    return engine.simulate(
        "mine", order, DATE, dt.time(9), end_time, list(allowed), travel, **kw
    ).pattern


def rules(pattern) -> list[str]:
    return [v.rule for v in pattern.violations]


def test_도착_출발_시각을_차례로_계산한다():
    order = [engine.Place("a", "A", dwell_min=60), engine.Place("b", "B", dwell_min=30)]
    p = run(order)
    assert [(s.arrive_at, s.leave_at) for s in p.stops] == [
        (dt.time(9), dt.time(10)),
        (dt.time(10, 10), dt.time(10, 40)),
    ]
    assert p.legs[0].mode == "walk"  # 15분 이하라 도보
    assert p.violations == []


def test_위반은_DB_명세_모양이다():
    order = [engine.Place("a", "니조성", hours=hours("09:00", "17:00", dows=[0, 1]))]
    v = run(order).violations[0]
    assert v.model_dump() == {
        "place_id": "a",
        "rule": "closed_day",
        "detail": "니조성은 이날 쉬는 날이에요",  # 받침에 맞는 조사
    }


def test_입관_마감_뒤에_도착하면_after_close():
    # 09:00 + 400분 + 도보 10분 = 15:50 도착, 16:00 에 닫으니 입관 마감(15:30) 뒤
    order = [
        engine.Place("a", "A", dwell_min=400),
        engine.Place("b", "B", hours=hours("09:00", "16:00"), dwell_min=5),
    ]
    p = run(order)
    assert rules(p) == ["after_close"] and "입관 마감(15:30)" in p.violations[0].detail


def test_입관_마감_시각에_딱_맞춰_도착해도_after_close():
    # 09:00 + 380분 + 도보 10분 = 15:30 도착 = 입관 마감(16:00 - 30분)
    order = [
        engine.Place("a", "A", dwell_min=380),
        engine.Place("b", "B", hours=hours("09:00", "16:00"), dwell_min=5),
    ]
    p = run(order)
    assert p.stops[1].arrive_at == dt.time(15, 30)
    assert rules(p) == ["after_close"]


def test_머무는_동안_닫히면_after_close():
    # 15:20 도착(입관 마감 전)인데 60분 머물면 16:20 — 머무는 동안 닫힘
    order = [
        engine.Place("a", "A", dwell_min=370),
        engine.Place("b", "B", hours=hours("09:00", "16:00"), dwell_min=60),
    ]
    p = run(order)
    assert rules(p) == ["after_close"] and "머무는 동안" in p.violations[0].detail


def test_열기_전에_도착하면_기다린다():
    order = [engine.Place("a", "A", hours=hours("10:00", "17:00"), dwell_min=30)]
    stop = run(order).stops[0]
    assert stop.wait_min == 60 and stop.leave_at == dt.time(10, 30)


def test_마감_시각을_넘기면_over_time():
    order = [engine.Place("a", "A", dwell_min=600)]
    p = run(order, end_time=dt.time(18))
    assert rules(p) == ["over_time"] and p.violations[0].place_id is None
    assert "60분" in p.violations[0].detail


def test_비_오는_날_실외면_rain_outdoor():
    order = [engine.Place("a", "A", outdoor=True)]
    assert rules(run(order, rain=True)) == ["rain_outdoor"]


def test_직접_고른_이동수단이_있으면_그것을_쓴다():
    order = [engine.Place("a", "A", mode_to_next="transit"), engine.Place("b", "B")]
    assert run(order).legs[0].mode == "transit"


def test_도보가_15분을_넘으면_가장_빠른_수단():
    order = [engine.Place("a", "A"), engine.Place("b", "B")]
    p = run(order, travel=fixed({"walk": 40, "transit": 25}))
    assert p.legs[0].mode == "transit" and p.legs[0].minutes == 25


def test_구간마다_실제_출발_시각으로_이동시간을_묻는다():
    seen: list[dt.datetime] = []

    def travel(a, b, mode, depart):
        seen.append(depart)
        return 20, False

    order = [engine.Place("a", "A", dwell_min=90), engine.Place("b", "B"), engine.Place("c", "C")]
    run(order, allowed=("transit",), travel=travel)
    assert seen == [dt.datetime(2026, 12, 23, 10, 30), dt.datetime(2026, 12, 23, 11, 50)]


def test_좌표가_없으면_어림값을_쓴다():
    a, b = engine.Place("a", "A"), engine.Place("b", "B")
    assert engine.estimate_minutes(a, b, "walk") == (engine.FALLBACK_MOVE_MIN, True)


# ── 대안 순서 찾기 ──
S = engine.Place("s", "S", 35.0, 135.0)
NEAR = engine.Place("near", "Near", 35.01, 135.01)
FAR = engine.Place("far", "Far", 35.05, 135.05, hours=hours("09:00", "11:00"))


def find(order, **kw):
    return engine.search(order, DATE, dt.time(9), None, ["walk", "transit"], **kw)


def test_제약을_다_지키는_순서_중_이동이_가장_짧은_것을_고른다():
    found = find([S, NEAR, FAR])
    assert found.any_feasible
    ids = [p.place_id for p in found.fastest]
    # Far 는 11시에 닫아 맨 앞이어야 하고, 그다음은 이동이 짧은 순서
    assert ids[0] == "far"
    mine = run([S, NEAR, FAR], travel=engine.estimate_minutes)
    assert rules(mine) == ["after_close"]


def test_여유가_가장_큰_순서는_가장_빠른_순서와_같으면_뺀다():
    found = find([S, NEAR])
    assert found.fastest is not None and found.roomiest is None


def test_여유가_가장_큰_순서는_빠듯한_곳의_남는_시간이_최대():
    a = engine.Place("a", "A", 35.0, 135.0, hours=hours("09:00", "12:00"))
    b = engine.Place("b", "B", 35.003, 135.0)  # 300m · 영업시간 모름
    c = engine.Place("c", "C", 35.02, 135.0, hours=hours("09:00", "13:00"))  # 2km
    found = find([a, b, c])
    # 이동이 가장 짧은 건 A → B → C 지만, C 가 13시에 닫으니 C 를 먼저 가는 쪽이 여유가 크다
    assert [p.place_id for p in found.fastest] == ["a", "b", "c"]
    assert [p.place_id for p in found.roomiest] == ["a", "c", "b"]


def test_지킬_순서가_없으면_any_feasible_이_거짓():
    closed = engine.Place("c", "C", hours=hours("09:00", "17:00", dows=[0]))
    found = find([S, closed])
    assert not found.any_feasible and found.fastest is None
    assert engine.unfixable([S, closed], DATE, rain=False) == [closed]


def test_8곳_이상이면_찾지_않는다():
    many = [engine.Place(str(i), str(i)) for i in range(8)]
    assert find(many).searched is False


def test_내_순서와_같거나_나아지는_게_적으면_보여주지_않는다():
    mine = run([S, NEAR], travel=engine.estimate_minutes)
    same = run([S, NEAR], travel=engine.estimate_minutes)
    other = run([NEAR, S], travel=engine.estimate_minutes)
    assert not engine.worth_showing(mine, same)
    assert not engine.worth_showing(mine, other)  # 위반도 없고 이동도 10분 안 줄어듦


def test_병목_문구는_장소_이름으로():
    a = engine.Place("a", "기요미즈데라", 34.99, 135.78)
    b = engine.Place("b", "아라시야마", 35.01, 135.67)
    p = run([a, b], allowed=("walk",), travel=fixed({"walk": 50}))
    assert engine.bottleneck_text(p, {"a": a.name, "b": b.name}) == (
        "기요미즈데라 → 아라시야마 이동이 50분이에요"
    )


# ── Places 영업시간 바꾸기 ──
def test_Places_영업시간을_우리_요일로_바꾼다():
    regular = {
        "periods": [
            # Google 요일 0 = 일요일 → 우리 6
            {"open": {"day": 0, "hour": 9, "minute": 0}, "close": {"day": 0, "hour": 17}},
            # 새벽에 닫으면 그날 23:59 까지
            {"open": {"day": 5, "hour": 18}, "close": {"day": 6, "hour": 2}},
        ]
    }
    got = [(h.dows, h.open_time, h.close_time) for h in opening_hours(regular)]
    assert got == [
        ([6], dt.time(9), dt.time(17)),
        ([4], dt.time(18), dt.time(23, 59)),
    ]


def test_닫는_시각이_없으면_24시간():
    got = opening_hours({"periods": [{"open": {"day": 0, "hour": 0, "minute": 0}}]})
    assert got[0].dows == [0, 1, 2, 3, 4, 5, 6]
    assert got[0].open_time == dt.time(0) and got[0].close_time == dt.time(23, 59)
    assert opening_hours(None) == []


# ── 외부 API 보호 ──
def test_NAVITIME_호출_수는_한국_날짜가_바뀌면_0부터(monkeypatch):
    from app.domains.verify import clients

    count = clients._DailyCount()
    monkeypatch.setattr(clients, "get_today", lambda: dt.date(2026, 12, 8))
    assert [count.take(2) for _ in range(3)] == [True, True, False]
    monkeypatch.setattr(clients, "get_today", lambda: dt.date(2026, 12, 9))
    assert count.take(2) is True


def test_비_판정은_70퍼센트부터():
    from app.domains.verify.clients import RAIN_PROBABILITY

    assert RAIN_PROBABILITY == 70
