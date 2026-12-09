"""장소 찾기 — 웹서버 /mcp 없이 가짜 검색으로 본다. Claude 도 부르지 않는다."""

from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent import main, places, ui
from tabidori_contracts.graph import FirstViewInput

KYOTO = (35.0035, 135.768)
INPUT = FirstViewInput(
    area="교토",
    area_id=7,
    area_center=KYOTO,
    today="2026-12-08",
    modes=["walk"],
    wish="골목 산책",
    spots=[],
)
SANNEN = {"name": "산넨자카", "name_ja": "三年坂", "indoor": False}
SCREEN = """<a2ui>
surface("first")
root = Column([c1])
c1 = SpotCard("ChIJ-sannen", "돌계단 골목이에요.", Event("add_spot", {spotId: "ChIJ-sannen"}))
</a2ui>"""


class FakeSearch:
    """search_places 대신. 받은 인자를 남기고, 이름표대로 결과를 준다."""

    def __init__(self, hits: dict[str, list[dict]], fail: bool = False) -> None:
        self.hits, self.fail = hits, fail
        self.calls: list[tuple[str, dict]] = []

    async def __call__(self, name: str, args: dict) -> list[dict]:
        self.calls.append((name, args))
        if self.fail:
            raise places.McpError("도구 서버에 닿지 못함")
        return self.hits.get(args["query"], [])


def hit(pid: str, *, curated: bool = False, lat: float | None = 34.996) -> dict:
    return {"place_id": pid, "name": "Google 이름", "latitude": lat, "longitude": 135.78,
            "is_curated": curated}  # fmt: skip


@pytest.mark.anyio
async def test_찾은_곳은_우리가_붙인_이름으로_내보내고_지역은_코드가_묶는다():
    out: list[dict] = []
    search = FakeSearch({"三年坂": [hit("ChIJ-sannen")]})
    finder = places.Finder(plan_id="plan-1", area_id=7, emit=out.append, call=search)
    said, failed = await finder.run("find_places", {"places": [SANNEN]})
    assert (said, failed) == ("산넨자카: id ChIJ-sannen", False)
    assert search.calls == [
        ("search_places", {"plan_id": "plan-1", "query": "三年坂", "area_id": 7})
    ]
    spot = out[0]["spots"]["ChIJ-sannen"]
    # Google 이름은 남기지 않는다(약관) — 카드 제목은 Claude 가 붙인 한국어
    assert (out[0]["type"], spot["name"], spot["nameJa"], spot["aiPick"]) == (
        "found", "산넨자카", "三年坂", True,
    )  # fmt: skip


@pytest.mark.anyio
async def test_큐레이션이면_AI_추천이_아니고_좌표_없는_결과는_건너뛴다():
    out: list[dict] = []
    search = FakeSearch({"東福寺": [hit("ChIJ-nolat", lat=None), hit("ChIJ-tofu", curated=True)]})
    finder = places.Finder(plan_id="plan-1", area_id=7, emit=out.append, call=search)
    await finder.run(
        "find_places", {"places": [{**SANNEN, "name": "도후쿠지", "name_ja": "東福寺"}]}
    )
    assert list(out[0]["spots"]) == ["ChIJ-tofu"]
    assert out[0]["spots"]["ChIJ-tofu"]["aiPick"] is False


@pytest.mark.anyio
async def test_지역에서_먼_결과는_버리고_가까운_다음_결과를_쓴다():
    # 실측(12/08): 교토 일정에서 「츠키지 …」를 찾자 도쿄 가게가 걸렸다
    tokyo = {**hit("ChIJ-tokyo"), "latitude": 35.665, "longitude": 139.770}
    out: list[dict] = []
    search = FakeSearch({"築地": [tokyo, hit("ChIJ-kyoto")], "築地2": [tokyo]})
    finder = places.Finder(plan_id="plan-1", area_id=7, emit=out.append, call=search, center=KYOTO)
    want = {"name": "츠키지", "name_ja": "築地", "indoor": True}
    said, _ = await finder.run("find_places", {"places": [want, {**want, "name_ja": "築地2"}]})
    assert list(out[0]["spots"]) == ["ChIJ-kyoto"]
    assert said.splitlines()[1] == "츠키지: 이 지역 근처에 없음. 말없이 빼고 추천하지 않는다"


def test_거리_계산은_교토_도쿄가_약_370km():
    assert 360 < places.distance_km(KYOTO, (35.681, 139.767)) < 380
    assert places.distance_km(KYOTO, KYOTO) == 0


@pytest.mark.anyio
async def test_지도에_없으면_추천하지_말라고_돌려준다():
    finder = places.Finder(plan_id="plan-1", area_id=7, emit=lambda c: None, call=FakeSearch({}))
    said, failed = await finder.run("find_places", {"places": [SANNEN]})
    assert "추천하지 않는다" in said and failed is False
    assert finder.found == {}


@pytest.mark.anyio
async def test_검색이_실패하면_실패로_알려_Claude_가_사과하게_한다():
    finder = places.Finder(
        plan_id="plan-1", area_id=7, emit=lambda c: None, call=FakeSearch({}, fail=True)
    )
    said, failed = await finder.run("find_places", {"places": [SANNEN]})
    assert failed is True and places.NOT_FOUND_NOW in said


@pytest.mark.anyio
async def test_한_번_답할_때_찾는_곳은_상한까지_앞서_찾은_곳은_다시_찾지_않는다():
    search = FakeSearch({})
    finder = places.Finder(plan_id="plan-1", area_id=7, emit=lambda c: None, call=search)
    finder.found = places.load(
        {"ChIJ-sannen": {"name": "산넨자카", "nameJa": "三年坂", "indoor": False}}
    )
    many = [{"name": f"곳{i}", "name_ja": f"場所{i}", "indoor": False} for i in range(8)]
    said, _ = await finder.run("find_places", {"places": [SANNEN, *many]})
    assert len(search.calls) == places.MAX_NAMES
    assert said.splitlines()[0] == "산넨자카: id ChIJ-sannen"
    assert said.count("상한") == 8 - places.MAX_NAMES


@pytest.mark.anyio
async def test_일정_ID_가_없으면_검색하지_않고_실패로_알린다():
    search = FakeSearch({"三年坂": [hit("ChIJ-sannen")]})
    finder = places.Finder(plan_id=None, area_id=7, emit=lambda c: None, call=search)
    _, failed = await finder.run("find_places", {"places": [SANNEN]})
    assert failed is True and search.calls == []


@pytest.mark.anyio
async def test_토큰이_없으면_웹서버를_부르지_않고_실패한다(monkeypatch):
    monkeypatch.delenv("MCP_TOKEN", raising=False)
    with pytest.raises(places.McpError):
        await places.call_mcp("search_places", {"query": "三年坂"})


# ── 도구 차례 ──
class FakeStream:
    def __init__(self, text: str, final) -> None:
        self.text, self.final = text, final

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    @property
    async def text_stream(self):  # SDK 처럼 비동기 반복
        yield self.text

    async def get_final_message(self):
        return self.final


@pytest.mark.anyio
async def test_도구를_부르면_결과를_붙여_다시_묻고_말은_한_줄기로_잇는다(monkeypatch):
    use = SimpleNamespace(type="tool_use", id="t1", name="find_places", input={"places": [SANNEN]})
    rounds = [
        FakeStream("찾아볼게요.", SimpleNamespace(stop_reason="tool_use", content=[use])),
        FakeStream("여기예요.", SimpleNamespace(stop_reason="end_turn", content=[])),
    ]
    sent: list[dict] = []

    class Messages:
        def stream(self, **kw):
            sent.append(kw)
            return rounds[len(sent) - 1]

    monkeypatch.setattr(ui, "AsyncAnthropic", lambda: SimpleNamespace(messages=Messages()))
    ran: list = []

    async def run(name, args):
        ran.append((name, args))
        return "산넨자카: id ChIJ-sannen", False

    tools = ui.Tools(specs=[places.TOOL], run=run)
    text = "".join(
        [c async for c in ui.claude_text("sys", [{"role": "user", "content": "q"}], tools)]
    )
    assert text == "찾아볼게요.\n여기예요."
    assert ran == [("find_places", {"places": [SANNEN]})]
    result = sent[1]["messages"][-1]["content"][0]
    assert (result["tool_use_id"], result["is_error"]) == ("t1", False)
    assert "tool_choice" not in sent[1]


@pytest.mark.anyio
async def test_차례_상한에_닿으면_도구를_못_부르게_한다(monkeypatch):
    use = SimpleNamespace(type="tool_use", id="t", name="find_places", input={"places": []})
    sent: list[dict] = []

    class Messages:
        def stream(self, **kw):
            sent.append(kw)
            return FakeStream("", SimpleNamespace(stop_reason="tool_use", content=[use]))

    monkeypatch.setattr(ui, "AsyncAnthropic", lambda: SimpleNamespace(messages=Messages()))

    async def run(name, args):
        return "", False

    tools = ui.Tools(specs=[places.TOOL], run=run)
    _ = [c async for c in ui.claude_text("sys", [{"role": "user", "content": "q"}], tools)]
    assert len(sent) == ui.MAX_TOOL_ROUNDS + 1
    assert sent[-1]["tool_choice"] == {"type": "none"}


# ── 그래프 ──
def calling_tool_then(screen: str):
    """가짜 Claude: 먼저 산넨자카를 찾고, 그다음 화면을 쓴다."""

    async def stream(system, turns, tools=None):
        if tools is not None:
            await tools.run("find_places", {"places": [SANNEN]})
        yield screen

    return stream


@pytest.mark.anyio
async def test_찾은_곳은_화면보다_먼저_나가고_다음_답장에도_다시_알린다(monkeypatch):
    search = FakeSearch({"三年坂": [hit("ChIJ-sannen")]})
    monkeypatch.setattr(places, "call_mcp", search)
    graph = main.builder.compile(checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "plan-1"}}
    monkeypatch.setattr(ui, "claude_text", calling_tool_then(SCREEN))
    first = [
        c async for c in graph.astream({"start": INPUT.model_dump(mode="json")}, cfg,
                                       stream_mode="custom")
    ]  # fmt: skip
    assert first[0]["type"] == "found"
    assert any(c["type"] == "a2ui" for c in first)
    # 일정 · 지역은 실행 설정과 착지 입력에서 — Claude 가 정하지 않는다
    assert (search.calls[0][1]["plan_id"], search.calls[0][1]["area_id"]) == ("plan-1", 7)

    seen: list = []

    async def reply_stream(system, turns, tools=None):
        seen.append(turns)
        yield "좋아요."

    monkeypatch.setattr(ui, "claude_text", reply_stream)
    again = [
        c
        async for c in graph.astream(
            {"messages": [{"role": "user", "content": "또?"}], "tray": []},
            cfg,
            stream_mode="custom",
        )
    ]
    assert again[0]["type"] == "found" and "ChIJ-sannen" in again[0]["spots"]
    assert "산넨자카 (id: ChIJ-sannen)" in seen[0][-1]["content"]
    assert len(search.calls) == 1  # 다시 검색하지 않는다


def test_블록_밖의_말에_진행_보고와_안쪽_말을_쓰지_말라고_이른다():
    # 실측(12/08): 「spots가 비어 있으니 … 확인하겠습니다」 「wish에 맞는 곳이 확인됐습니다」가
    # 말풍선에 그대로 나왔다
    assert "일하는 과정을 보고하지 않는다" in ui.RULES and "안쪽 말도 쓰지 않는다" in ui.RULES


LEAK = """wish가 비어 있으니 스팟은 고르지 않고, 한마디와 선택 칩 하나로 짭니다.

교토에 내려앉았어요.
<a2ui>
surface("first")
root = Column([note])
note = Note("어떤 하루를 보내고 싶어요?", "info", "torii")
</a2ui>
spots에서 골랐어요. 마음에 들면 담아 보세요."""


@pytest.mark.anyio
async def test_안쪽_말이_든_줄은_말풍선에_내보내지_않는다():
    async def stream(system, turns, tools=None):
        for i in range(0, len(LEAK), 5):  # 조각이 줄 중간에서 끊겨도
            yield LEAK[i : i + 5]

    out: list[dict] = []
    raw = await ui.stream_ui("sys", [], out.append, stream)
    said = "".join(c["text"] for c in out if c["type"] == "say")
    assert "wish" not in said and "spots" not in said
    assert "교토에 내려앉았어요." in said and "담아 보세요" not in said
    # 말이 부품보다 먼저 — 모은 말을 부품 앞에 내보낸다
    kinds = [c["type"] for c in out]
    assert kinds.index("say") < kinds.index("a2ui")
    assert raw == LEAK  # 대화 기록에는 Claude 가 쓴 그대로


def test_한국어에_붙은_영어_안쪽_말도_잡고_보통_말은_통과시킨다():
    g = ui.SayGuard()
    assert g.feed("id를 확인했어요\n") == []
    assert g.feed("말차 한 잔 어때요?\n") == ["말차 한 잔 어때요?\n"]
    assert g.feed("Ideal 한 날씨예요") == [] and g.flush() == ["Ideal 한 날씨예요"]
