from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.domains.areas.service import get_area_names
from app.domains.intake.clients import LineReaderError
from app.domains.intake.router import get_reader, get_today
from app.domains.intake.service import resolve_date, to_response
from app.main import app
from tabidori_contracts.intake import DateMeaning, LineReading

MON = date(2026, 11, 23)  # 월요일
SUN = date(2026, 11, 22)  # 일요일
AREAS = ["오사카", "교토"]


def meaning(**kw) -> DateMeaning:
    return DateMeaning(phrase=kw.pop("phrase", "표현"), **kw)


def reading(**kw) -> LineReading:
    base = dict(area=None, area_phrase=None, date=None, modes=[], unsupported_modes=[], wish=None)
    return LineReading(**(base | kw))


# ── 날짜: Claude는 뜻만, 계산은 서버 ──


@pytest.mark.parametrize(
    ("today", "m", "expected"),
    [
        # 돌아오는 일요일 — 오늘이 일요일이면 다음 일요일
        (MON, meaning(kind="next_weekday", weekday=6), date(2026, 11, 29)),
        (SUN, meaning(kind="next_weekday", weekday=6), date(2026, 11, 29)),
        # 이번 주 / 다음 주 (주는 월요일 시작)
        (MON, meaning(kind="weekday_of_week", weekday=6, week_offset=0), date(2026, 11, 29)),
        (MON, meaning(kind="weekday_of_week", weekday=6, week_offset=1), date(2026, 12, 6)),
        # 일요일에 말한 "다음 주 토요일"은 내일부터 시작하는 주의 토요일
        (SUN, meaning(kind="weekday_of_week", weekday=5, week_offset=1), date(2026, 11, 28)),
        # 날짜
        (MON, meaning(kind="month_day", month=12, day=3), date(2026, 12, 3)),
        (MON, meaning(kind="month_day", month=1, day=10), date(2027, 1, 10)),  # 해 넘김
        (MON, meaning(kind="month_day", month=11, day=23), date(2026, 11, 23)),  # 오늘은 된다
        # 달을 말하지 않은 "3일"이 이미 지났으면 다음 달
        (MON, meaning(kind="month_day", day=3), date(2026, 12, 3)),
        (MON, meaning(kind="month_day", day=28), date(2026, 11, 28)),
        (date(2026, 12, 20), meaning(kind="month_day", day=3), date(2027, 1, 3)),
        # 오늘 · 내일 · 모레
        (MON, meaning(kind="days_from_today", days=0), MON),
        (MON, meaning(kind="days_from_today", days=2), date(2026, 11, 25)),
    ],
)
def test_날짜_뜻을_실제_날짜로_바꾼다(today, m, expected):
    assert resolve_date(m, today) == (expected, None)


@pytest.mark.parametrize(
    "m",
    [
        meaning(kind="weekday_of_week", weekday=0, week_offset=0, phrase="이번 주 월요일"),
        meaning(kind="month_day", month=2, day=30, phrase="2월 30일"),
        meaning(kind="next_weekday", weekday=9, phrase="이상한 요일"),
        meaning(kind="month_day", phrase="날짜만"),
    ],
)
def test_못_정하는_날짜는_비우고_이유를_남긴다(m):
    when, why = resolve_date(m, date(2026, 11, 25))  # 수요일
    assert when is None
    assert why and m.phrase in why


def test_지난_날짜는_이미_지났다고_알린다():
    _, why = resolve_date(
        meaning(kind="weekday_of_week", weekday=0, week_offset=0, phrase="이번 주 월요일"),
        date(2026, 11, 25),
    )
    assert why == "'이번 주 월요일'(11월 23일)은 이미 지났어요"


# ── 칸 검사 ──


def test_목록_밖_지역은_비우고_준비중이라고_알린다():
    res = to_response(reading(area=None, area_phrase="삿포로"), today=MON, areas=AREAS)
    assert res.area is None
    assert res.notes[0].field == "area"
    assert res.notes[0].message == "'삿포로'는 아직 준비 중이에요. 지금은 오사카 · 교토만 돼요"


def test_Claude가_목록에_없는_이름을_넣어도_서버가_거른다():
    res = to_response(reading(area="도쿄", area_phrase="도쿄"), today=MON, areas=AREAS)
    assert res.area is None


def test_이동수단은_버튼_순서로_한번씩_지원하지_않는_것은_알린다():
    res = to_response(
        reading(modes=["car", "walk", "walk"], unsupported_modes=["자전거"]), today=MON, areas=AREAS
    )
    assert res.modes == ["walk", "car"]
    assert res.notes[0].field == "modes"
    assert res.notes[0].message.startswith("자전거는 지원하지 않아요")


def test_다_맞으면_메모가_없다():
    res = to_response(
        reading(
            area="교토",
            area_phrase="교토",
            date=meaning(kind="next_weekday", weekday=6),
            modes=["walk", "transit"],
            wish=" 단풍이랑 말차 ",
        ),
        today=MON,
        areas=AREAS,
    )
    assert (res.area, res.date, res.modes, res.wish, res.notes) == (
        "교토",
        date(2026, 11, 29),
        ["walk", "transit"],
        "단풍이랑 말차",
        [],
    )


# ── API: Claude는 가짜로 바꿔 끼운다 ──


class FakeReader:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    async def read(self, line, *, today, areas):
        self.calls.append((line, today, areas))
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def client():
    # 지역 목록(DB)은 test_areas.py 가 본다
    app.dependency_overrides[get_area_names] = lambda: AREAS
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_API는_한_줄을_칸으로_돌려준다(client):
    fake = FakeReader(reading(area="오사카", date=meaning(kind="days_from_today", days=1)))
    app.dependency_overrides[get_reader] = lambda: fake
    app.dependency_overrides[get_today] = lambda: MON
    res = client.post("/api/intake/read-line", json={"line": "내일 오사카"})
    assert res.status_code == 200
    assert res.json() == {
        "area": "오사카",
        "date": "2026-11-24",
        "modes": [],
        "wish": None,
        "notes": [],
    }
    assert fake.calls == [("내일 오사카", MON, AREAS)]


def test_Claude가_실패하면_502_원인은_로그에만(client, caplog):
    app.dependency_overrides[get_reader] = lambda: FakeReader(error=LineReaderError("timeout"))
    res = client.post("/api/intake/read-line", json={"line": "교토"})
    assert res.status_code == 502
    assert "timeout" not in res.text
    assert "timeout" in caplog.text


def test_Claude_클라이언트는_요청마다_새로_만들지_않는다(monkeypatch):
    monkeypatch.setattr("app.domains.intake.router.settings.anthropic_api_key", "sk-test")
    assert get_reader() is get_reader()


def test_키가_없으면_503(client, monkeypatch):
    monkeypatch.setattr("app.domains.intake.router.settings.anthropic_api_key", "")
    res = client.post("/api/intake/read-line", json={"line": "교토"})
    assert res.status_code == 503


@pytest.mark.parametrize("line", ["", "가" * 201])
def test_빈_줄이나_너무_긴_줄은_422(client, line):
    app.dependency_overrides[get_reader] = lambda: FakeReader()
    assert client.post("/api/intake/read-line", json={"line": line}).status_code == 422
