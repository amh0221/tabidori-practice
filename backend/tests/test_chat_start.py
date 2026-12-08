"""대화 시작(착지) — 에이전트 서버 없이 중계 규칙을 본다. 가짜 창구가 그래프 조각을 흘린다."""

import datetime as dt
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.clock import get_today
from app.domains.chat import dev_data
from app.domains.chat.plan import PlanForChat, get_candidates, get_chat_plan
from app.domains.chat.router import get_gateway
from app.main import app

PLAN = uuid4()
# 중계 규칙만 본다 — 후보는 짧은 이름표로(dev_data 의 장소 ID 와 무관하게)
CANDIDATES = dev_data.as_candidates(
    [
        ("tofukuji", "도후쿠지", "東福寺", ["단풍"], False, 34.976, 135.7738),
        ("eikando", "에이칸도", "永観堂", ["단풍"], False, 35.0149, 135.7942),
        ("museum", "교토 국립박물관", "京都国立博物館", ["박물관"], True, 34.99, 135.7731),
    ]
)
CHAT_PLAN = PlanForChat(plan_id=PLAN, area="교토", date=None, modes=["walk", "transit"])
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
    dated = PlanForChat(plan_id=PLAN, area="오사카", date=dt.date(2027, 4, 3), modes=["car"])
    app.dependency_overrides[get_chat_plan] = lambda: dated
    app.dependency_overrides[get_today] = lambda: dt.date(2026, 12, 3)
    ev = events(client.post(URL, json={}))
    assert (gw.started_with.area, gw.started_with.date) == ("오사카", dt.date(2027, 4, 3))
    assert gw.started_with.modes == ["car"]
    # 12월이 아니라 4월 여행이라 벚꽃은 남고 단풍이 떨어진다
    sent = ev[2]["message"]["updateComponents"]["components"]
    assert [n.get("sticker") for n in sent] == ["sakura", None]
