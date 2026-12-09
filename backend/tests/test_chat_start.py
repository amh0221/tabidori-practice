"""대화 시작(착지) — 에이전트 서버 없이 중계 규칙을 본다. 가짜 창구가 그래프 조각을 흘린다."""

import datetime as dt
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.clock import get_today
from app.domains.chat.plan import PlanForChat, get_candidates, get_chat_plan
from app.domains.chat.router import get_gateway, get_remember
from app.main import app
from tabidori_contracts.graph import SpotCandidate
from tabidori_contracts.ui_parts import SpotView

PLAN = uuid4()
Row = tuple[str, str, str, bool]


def candidates(rows: list[Row]) -> tuple[list[SpotCandidate], dict[str, SpotView]]:
    """중계 규칙만 본다 — 후보는 짧은 이름표로(id, 이름, 현지 표기, 실내)."""
    return (
        [SpotCandidate(id=i, name=n, indoor=indoor) for i, n, _, indoor in rows],
        {i: SpotView(name=n, name_ja=ja, indoor=indoor) for i, n, ja, indoor in rows},
    )


CANDIDATES = candidates(
    [
        ("tofukuji", "도후쿠지", "東福寺", False),
        ("eikando", "에이칸도", "永観堂", False),
        ("museum", "교토 국립박물관", "京都国立博物館", True),
    ]
)
CHAT_PLAN = PlanForChat(plan_id=PLAN, area="교토", area_id=1, date=None, modes=["walk", "transit"])
URL = f"/api/plans/{PLAN}/chat/start"


def create(*components: dict) -> dict:
    return {
        "type": "a2ui",
        "message": {
            "version": "1.0",
            "createSurface": {
                "surfaceId": "first",
                "catalogId": "https://tabidori.dev/catalogs/paper/v1.json",
                "components": [{"id": "root", "component": "Column", "children": ["n"]}],
            },
        },
    }


def update(*components: dict) -> dict:
    return {
        "type": "a2ui",
        "message": {
            "version": "1.0",
            "updateComponents": {"surfaceId": "first", "components": list(components)},
        },
    }


def card(cid: str, spot: str) -> dict:
    return {"id": cid, "component": "SpotCard", "spotId": spot, "reason": "좋아요"}


def note(cid: str, sticker: str) -> dict:
    return {"id": cid, "component": "Note", "text": "한마디", "sticker": sticker}


def found(place_id: str, name: str, *, curated: bool = False) -> dict:
    """그래프가 장소 검색으로 확인한 스팟 조각."""
    spot = {"name": name, "nameJa": name, "indoor": False, "lat": 35.0, "lng": 135.78}
    return {"type": "found", "spots": {place_id: {**spot, "aiPick": not curated}}}


class Remembered(list):
    """남긴 이름표를 기록한다. DB 에 남는지는 test_chat_plan.py 가 본다.
    labels 는 이미 이름표에 있던 이름(고친 이름)인 척한다."""

    labels: dict[str, tuple[str, str | None]] = {}

    async def append_async(self, spots: dict[str, SpotView]) -> dict:
        self.append(spots)
        return {i: self.labels[i] for i in spots if i in self.labels}


remembered = Remembered()


async def remember_nothing(spots: dict[str, SpotView]) -> dict:
    return {}


class FakeGateway:
    def __init__(self, chunks: list, *, taken: bool = False, fail: bool = False) -> None:
        self.chunks, self.taken, self.fail = chunks, taken, fail
        self.released = False
        self.started_with = None

    async def claim_thread(self, plan_id):
        return not self.taken

    async def release_thread(self, plan_id):
        self.released = True

    async def first_view(self, plan_id, start):
        self.started_with = start
        for c in self.chunks:
            yield c
        if self.fail:
            raise RuntimeError("Claude 가 실패함")


@pytest.fixture
def use():
    def _use(gw: FakeGateway) -> TestClient:
        app.dependency_overrides[get_gateway] = lambda: gw
        # 주인 확인 · DB 는 test_chat_plan.py 가 본다. 여기서는 중계 규칙만
        app.dependency_overrides[get_chat_plan] = lambda: CHAT_PLAN
        app.dependency_overrides[get_candidates] = lambda: CANDIDATES
        app.dependency_overrides[get_remember] = lambda: remembered.append_async
        return TestClient(app)

    yield _use
    app.dependency_overrides.clear()


def events(res) -> list[dict]:
    return [json.loads(line[5:]) for line in res.text.splitlines() if line.startswith("data:")]


def test_화면이_생기면_바로_데이터를_붙이고_끝_조각으로_닫는다(use):
    gw = FakeGateway([{"type": "say", "text": "단풍"}, create(), update(card("n", "tofukuji"))])
    res = use(gw).post(URL, json={"wish": "단풍이랑 말차"})
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    ev = events(res)
    assert [e["type"] for e in ev] == ["say", "a2ui", "a2ui", "a2ui", "end"]
    data = ev[2]["message"]["updateDataModel"]
    assert data["path"] == "/"
    assert data["value"]["spots"]["tofukuji"]["name"] == "도후쿠지"
    assert gw.started_with.wish == "단풍이랑 말차"
    assert gw.started_with.area == "교토"


def test_없는_스팟_카드는_브라우저로_보내지_않는다(use):
    gw = FakeGateway([create(), update(card("a", "nowhere")), update(card("b", "eikando"))])
    ev = events(use(gw).post(URL, json={}))
    sent = [
        c["spotId"]
        for e in ev
        if e["type"] == "a2ui" and "updateComponents" in e["message"]
        for c in e["message"]["updateComponents"]["components"]
    ]
    assert sent == ["eikando"]


def test_날짜가_없으면_오늘의_계절에_안_맞는_그림만_뗀다(use):
    notes = update(note("a", "sakura"), note("b", "maple"), note("c", "torii"))
    gw = FakeGateway([create(), notes])
    app.dependency_overrides[get_today] = lambda: dt.date(2026, 12, 3)
    ev = events(use(gw).post(URL, json={}))
    sent = ev[2]["message"]["updateComponents"]["components"]
    assert [n.get("sticker") for n in sent] == [None, "maple", "torii"]
    assert "sticker" not in sent[0]
    assert sent[0]["text"] == "한마디"
    assert gw.started_with.today == dt.date(2026, 12, 3)


def test_질문_부품은_처음_것만_보낸다_같은_부품이_다시_오는_것은_괜찮다(use):
    act = {"event": {"name": "pick"}}
    chips = {
        "id": "ask",
        "component": "ChoiceChips",
        "question": "어떤 하루?",
        "options": ["단풍", "전망"],
        "onChoose": act,
    }
    date = {"id": "when", "component": "DateAsk", "question": "언제?", "onPick": act}
    gw = FakeGateway([create(), update(chips), update(date, card("c", "eikando")), update(chips)])
    ev = events(use(gw).post(URL, json={}))
    sent = [
        c["id"]
        for e in ev
        if e["type"] == "a2ui" and "updateComponents" in e["message"]
        for c in e["message"]["updateComponents"]["components"]
    ]
    assert sent == ["ask", "c", "ask"]


def test_계약에_안_맞는_메시지와_모르는_조각은_버린다(use):
    bad = update({"id": "x", "component": "Banner"})
    gw = FakeGateway([create(), bad, {"type": "nope"}, {"type": "problem", "detail": "깨짐"}])
    ev = events(use(gw).post(URL, json={}))
    assert [e["type"] for e in ev] == ["a2ui", "a2ui", "end"]


def test_실패하면_오류_문장을_보내고_다시_시작할_수_있게_스레드를_지운다(use):
    gw = FakeGateway([create()], fail=True)
    ev = events(use(gw).post(URL, json={}))
    assert [e["type"] for e in ev] == ["a2ui", "a2ui", "error", "end"]
    assert gw.released


def test_이미_시작한_일정은_409(use):
    res = use(FakeGateway([], taken=True)).post(URL, json={})
    assert res.status_code == 409


def test_바디가_틀리면_스레드를_만들기_전에_422(use):
    gw = FakeGateway([])
    called = []

    async def claim(plan_id):
        called.append(plan_id)
        return True

    gw.claim_thread = claim
    res = use(gw).post(URL, json={"wish": ""})
    assert res.status_code == 422
    assert called == []


def test_스웨거에_스트림_조각_모양이_나온다():
    op = app.openapi()["paths"]["/api/plans/{plan_id}/chat/start"]["post"]
    item = op["responses"]["200"]["content"]["text/event-stream"]["itemSchema"]
    kinds = item["properties"]["data"]["contentSchema"]["discriminator"]["mapping"]
    assert set(kinds) == {"a2ui", "say", "error", "end"}
    assert {"404", "409", "422"} <= op["responses"].keys()


def test_일정의_지역_날짜_이동수단을_에이전트에_넘기고_계절은_여행_날짜로_본다(use):
    notes = update(note("a", "sakura"), note("b", "maple"))
    gw = FakeGateway([create(), notes])
    client = use(gw)
    dated = PlanForChat(
        plan_id=PLAN, area="오사카", area_id=2, date=dt.date(2027, 4, 3), modes=["car"]
    )
    app.dependency_overrides[get_chat_plan] = lambda: dated
    app.dependency_overrides[get_today] = lambda: dt.date(2026, 12, 3)
    ev = events(client.post(URL, json={}))
    assert (gw.started_with.area, gw.started_with.date) == ("오사카", dt.date(2027, 4, 3))
    assert gw.started_with.modes == ["car"]
    # 12월이 아니라 4월 여행이라 벚꽃은 남고 단풍이 떨어진다
    sent = ev[2]["message"]["updateComponents"]["components"]
    assert [n.get("sticker") for n in sent] == ["sakura", None]


def test_찾은_스팟을_화면_데이터에_더하고_이름표를_남긴다(use):
    remembered.clear()
    remembered.labels = {}
    gw = FakeGateway([found("ChIJ-x", "산넨자카"), create(), update(card("c", "ChIJ-x"))])
    ev = events(use(gw).post(URL, json={"wish": "골목"}))
    assert [e["type"] for e in ev] == ["a2ui", "a2ui", "a2ui", "end"]
    spots = ev[1]["message"]["updateDataModel"]["value"]["spots"]
    assert spots["ChIJ-x"]["aiPick"] is True and spots["tofukuji"]["aiPick"] is False
    # 찾지 않았으면 걸렸을 카드가 통과한다
    assert ev[2]["message"]["updateComponents"]["components"][0]["spotId"] == "ChIJ-x"
    assert [list(r) for r in remembered] == [["ChIJ-x"]]
    assert remembered[0]["ChIJ-x"].name == "산넨자카"


def test_화면이_먼저_생기고_찾으면_데이터를_다시_넣는다(use):
    gw = FakeGateway([create(), found("ChIJ-x", "산넨자카"), update(card("c", "ChIJ-x"))])
    ev = events(use(gw).post(URL, json={}))
    assert [e["type"] for e in ev] == ["a2ui", "a2ui", "a2ui", "a2ui", "end"]
    assert "ChIJ-x" in ev[2]["message"]["updateDataModel"]["value"]["spots"]


def test_이름표를_못_남겨도_화면은_그린다(use):
    async def broken(spots):
        raise RuntimeError("DB 끊김")

    gw = FakeGateway([found("ChIJ-x", "산넨자카"), create(), update(card("c", "ChIJ-x"))])
    client = use(gw)
    app.dependency_overrides[get_remember] = lambda: broken
    ev = events(client.post(URL, json={}))
    assert "error" not in [e["type"] for e in ev]
    assert ev[2]["message"]["updateComponents"]["components"][0]["spotId"] == "ChIJ-x"


def test_큐레이션을_다시_찾아도_큐레이션_정보를_덮지_않는다(use):
    remembered.clear()
    remembered.labels = {}
    gw = FakeGateway([found("tofukuji", "토후쿠지", curated=True), create()])
    ev = events(use(gw).post(URL, json={}))
    assert ev[1]["message"]["updateDataModel"]["value"]["spots"]["tofukuji"]["nameJa"] == "東福寺"
    assert remembered == []


def test_이름표에_먼저_있던_이름이_카드에도_이긴다(use):
    # Claude 가 「넨넨자카」라고 틀려도, 관리자가 고쳐 둔 이름표가 있으면 카드도 그 이름으로
    remembered.clear()
    remembered.labels = {"ChIJ-x": ("산넨자카", "産寧坂")}
    gw = FakeGateway([found("ChIJ-x", "넨넨자카"), create(), update(card("c", "ChIJ-x"))])
    ev = events(use(gw).post(URL, json={}))
    spot = ev[1]["message"]["updateDataModel"]["value"]["spots"]["ChIJ-x"]
    assert (spot["name"], spot["nameJa"], spot["aiPick"]) == ("산넨자카", "産寧坂", True)
    remembered.labels = {}
