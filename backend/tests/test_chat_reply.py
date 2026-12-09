"""답장 보내기 — 에이전트 서버 없이 중계 규칙을 본다. 가짜 창구가 그래프 조각을 흘린다."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from tests.test_chat_start import (
    CANDIDATES,
    card,
    create,
    events,
    found,
    remember_nothing,
    update,
)

from app.domains.chat.plan import PlanForChat, get_candidates, get_chat_plan
from app.domains.chat.router import get_gateway, get_remember
from app.main import app
from tabidori_contracts.graph import TraySpot

PLAN = uuid4()
CHAT_PLAN = PlanForChat(plan_id=PLAN, area="교토", area_id=1, date=None, modes=["walk", "transit"])
URL = f"/api/plans/{PLAN}/chat"


class ReplyGateway:
    def __init__(self, chunks: list, *, status: str | None = "idle", fail: bool = False) -> None:
        self.chunks, self.status, self.fail = chunks, status, fail
        self.released = False
        self.sent: list[str] = []

    async def thread_status(self, plan_id):
        return self.status

    async def release_thread(self, plan_id):
        self.released = True

    async def reply(self, plan_id, text, tray=None):
        self.sent.append(text)
        self.tray = tray
        for c in self.chunks:
            yield c
        if self.fail:
            raise RuntimeError("Claude 가 실패함")


@pytest.fixture
def use():
    def _use(gw: ReplyGateway) -> TestClient:
        app.dependency_overrides[get_gateway] = lambda: gw
        # 주인 확인 · DB 는 test_chat_plan.py 가 본다. 여기서는 중계 규칙만
        app.dependency_overrides[get_chat_plan] = lambda: CHAT_PLAN
        app.dependency_overrides[get_candidates] = lambda: CANDIDATES
        app.dependency_overrides[get_remember] = lambda: remember_nothing
        return TestClient(app)

    yield _use
    app.dependency_overrides.clear()


def test_답장은_말과_새_화면을_보내고_화면에_데이터를_붙인다(use):
    gw = ReplyGateway([{"type": "say", "text": "실내로"}, create(), update(card("n", "museum"))])
    res = use(gw).post(URL, json={"text": "비 오면 어떡해?"})
    assert res.status_code == 200
    ev = events(res)
    assert [e["type"] for e in ev] == ["say", "a2ui", "a2ui", "a2ui", "end"]
    assert ev[2]["message"]["updateDataModel"]["value"]["spots"]["museum"]["name"]
    assert gw.sent == ["비 오면 어떡해?"]


def test_말로만_답하면_화면_조각_없이_말만_온다(use):
    gw = ReplyGateway([{"type": "say", "text": "좋아요"}])
    ev = events(use(gw).post(URL, json={"text": "응"}))
    assert [e["type"] for e in ev] == ["say", "end"]


def test_답장도_없는_스팟_카드는_거른다(use):
    gw = ReplyGateway([create(), update(card("a", "nowhere")), update(card("b", "eikando"))])
    ev = events(use(gw).post(URL, json={"text": "다른 곳은?"}))
    sent = [
        c["spotId"]
        for e in ev
        if e["type"] == "a2ui" and "updateComponents" in e["message"]
        for c in e["message"]["updateComponents"]["components"]
    ]
    assert sent == ["eikando"]


def test_착지_전이면_404(use):
    res = use(ReplyGateway([], status=None)).post(URL, json={"text": "안녕"})
    assert res.status_code == 404


@pytest.mark.parametrize("status", ["busy", "interrupted"])
def test_답하는_중이거나_카드를_기다리면_409(use, status):
    gw = ReplyGateway([], status=status)
    res = use(gw).post(URL, json={"text": "또 보냄"})
    assert res.status_code == 409
    assert gw.sent == []


def test_실패해도_스레드를_지우지_않는다(use):
    gw = ReplyGateway([{"type": "say", "text": "음"}], fail=True)
    ev = events(use(gw).post(URL, json={"text": "비 오면?"}))
    assert [e["type"] for e in ev] == ["say", "error", "end"]
    assert "답장" in ev[1]["detail"]
    assert not gw.released


def test_빈_답장은_상태를_보기_전에_422(use):
    gw = ReplyGateway([])
    asked = []

    async def status(plan_id):
        asked.append(plan_id)
        return "idle"

    gw.thread_status = status
    assert use(gw).post(URL, json={"text": ""}).status_code == 422
    assert asked == []


def test_스웨거에_답장_API_가_보인다():
    op = app.openapi()["paths"]["/api/plans/{plan_id}/chat"]["post"]
    assert op["summary"] == "답장 보내기"
    assert "text/event-stream" in op["responses"]["200"]["content"]
    assert {"404", "409", "422"} <= op["responses"].keys()


def test_지금_트레이를_답장과_같이_넘긴다(use):
    gw = ReplyGateway([{"type": "say", "text": "좋아요"}])
    client = use(gw)
    tray = [TraySpot(id="tofukuji", name="도후쿠지")]
    app.dependency_overrides[get_chat_plan] = lambda: PlanForChat(
        plan_id=PLAN, area="교토", area_id=1, date=None, modes=["walk"], tray=tray
    )
    client.post(URL, json={"text": "담은 곳 어때?"})
    assert gw.tray == tray


def test_앞서_찾은_스팟을_답장_때_다시_알리면_그_카드도_통과한다(use):
    gw = ReplyGateway([found("ChIJ-x", "산넨자카"), create(), update(card("c", "ChIJ-x"))])
    ev = events(use(gw).post(URL, json={"text": "다른 곳도"}))
    assert ev[1]["message"]["updateDataModel"]["value"]["spots"]["ChIJ-x"]["aiPick"] is True
    assert ev[2]["message"]["updateComponents"]["components"][0]["spotId"] == "ChIJ-x"
