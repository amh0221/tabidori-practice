"""첫 화면 — 실제 Claude 출력을 SDK 가 끊어 읽어 메시지로 바꾸는가. Claude 는 부르지 않는다."""

import json
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent import first_view, main, reply, ui
from tabidori_contracts.graph import FirstViewInput
from tabidori_contracts.ui_parts import UiMessage

FIXTURES = Path(__file__).parents[2] / "contracts" / "fixtures" / "genui"


def _load(p: Path) -> dict:
    return json.loads(p.read_text())


# 실측 때 깨졌던 출력(problems 가 있는 것)은 따로 본다
# Claude 가 문법을 틀린 것이라 지금도 깨지는 게 맞다
WITH_RAW = sorted(p for p in FIXTURES.glob("*-*.json") if "raw" in _load(p))
GOOD = [p for p in WITH_RAW if not _load(p).get("measure", {}).get("problems")]
BROKEN = [p for p in WITH_RAW if _load(p).get("measure", {}).get("problems")]

INPUT = FirstViewInput(
    area="교토",
    area_id=1,
    today="2026-12-03",
    modes=["walk"],
    wish="단풍이랑 말차",
    spots=[{"id": "tofukuji", "name": "도후쿠지", "tags": ["단풍"], "indoor": False}],
    facts={"closures": {"ippodo": "red", "museum": "orange"}, "weather": "rain"},
)

ROOT_FIRST = """먼저 단풍부터 볼게요.
<a2ui>
surface("first")
root = Column([note, c1])
note = Note("젖은 단풍은 색이 더 깊어 보여요.", "info", "maple")
c1 = SpotCard("tofukuji", "단풍 터널로 유명해요.", Event("add_spot", {spotId: "tofukuji"}))
</a2ui>"""


def fake(text: str, size: int = 7):
    async def stream(system: str, turns: list[dict[str, str]], tools=None):
        for i in range(0, len(text), size):
            yield text[i : i + size]

    return stream


def said(out: list[dict]) -> str:
    return "".join(c["text"] for c in out if c["type"] == "say")


async def run(text: str, size: int = 7) -> list[dict]:
    out: list[dict] = []
    await first_view.compose(INPUT, out.append, fake(text, size))
    return out


@pytest.mark.anyio
@pytest.mark.parametrize("path", GOOD, ids=lambda p: p.stem)
async def test_실제_출력은_SDK가_메시지로_바꾼다(path: Path):
    # 카탈로그 children 이 부품 참조 타입이 아니면 여기서 "root 에서 닿지 않는 부품"으로 깨진다
    out = await run(json.loads(path.read_text())["raw"])
    assert [c["type"] for c in out if c["type"] == "problem"] == []
    messages = [c["message"] for c in out if c["type"] == "a2ui"]
    assert messages
    for m in messages:
        UiMessage.model_validate(m)


@pytest.mark.anyio
@pytest.mark.parametrize("path", BROKEN, ids=lambda p: p.stem)
async def test_깨졌던_출력은_지금도_문제로_남고_멈추지_않는다(path: Path):
    out = await run(_load(path)["raw"])
    assert any(c["type"] == "problem" for c in out)


@pytest.mark.anyio
async def test_root_를_먼저_쓰면_부품이_하나씩_나온다():
    out = await run(ROOT_FIRST)
    kinds = [next(k for k in c["message"] if k != "version") for c in out if c["type"] == "a2ui"]
    assert kinds[0] == "createSurface"
    assert "updateComponents" in kinds[1:]
    assert said(out).strip() == "먼저 단풍부터 볼게요."
    assert out[0]["type"] == "say"


@pytest.mark.anyio
async def test_깨진_블록은_문제로만_남기고_멈추지_않는다():
    broken = ROOT_FIRST.replace("Column([note, c1])", "Column([note, c1, ghost])")
    out = await run(broken + "\n끝까지 읽어요.")
    assert any(c["type"] == "problem" for c in out)
    assert said(out).endswith("끝까지 읽어요.")


def test_프롬프트에_후보와_사실이_뜻으로_들어간다():
    body = json.loads(first_view.user_message(INPUT))
    assert body["facts"] == {"closed": ["ippodo"], "partly_closed": ["museum"], "weather": "rain"}
    assert body["spots"][0]["id"] == "tofukuji"
    assert body["date"] is None
    assert body["today"] == "2026-12-03"
    prompt = first_view.system_prompt()
    assert "root 를 맨 먼저" in prompt
    assert "sakura 는 3~4월" in prompt


def test_질문은_한_번에_하나_바라는_것이_없으면_스팟보다_질문이_먼저():
    # 질문 부품이 둘이면 하나를 고르는 순간 나머지가 사라졌다(12/05)
    for prompt in (first_view.system_prompt(), reply.system_prompt()):
        assert "화면에 하나만" in prompt
    assert "wish 가 비어 있으면 아직 스팟을 고르지 않는다" in first_view.system_prompt()


def test_동작_칸은_지도_모양이_아니라_Event_로_안내된다():
    # 우리 모델로 감싸면 "Map keys: event" 로 적혀 Claude 가 {event: "..."} 를 썼다(12/01)
    prompt = first_view.system_prompt()
    card = prompt[prompt.index("• SpotCard") : prompt.index("• WeatherNotice")]
    assert "Map keys" not in card


@pytest.mark.anyio
async def test_그래프는_조각을_custom_스트림으로_흘린다(monkeypatch):
    monkeypatch.setattr(ui, "claude_text", fake(ROOT_FIRST))
    chunks = [
        c
        async for c in main.graph.astream(
            {"start": INPUT.model_dump(mode="json")}, stream_mode="custom"
        )
    ]
    assert chunks[0]["type"] == "say"
    assert any(c["type"] == "a2ui" for c in chunks)


@pytest.mark.anyio
async def test_입력이_틀리면_그래프가_첫_노드에서_멈춘다():
    with pytest.raises(ValueError):
        await main.graph.ainvoke({"start": {"area": "교토"}})


def test_생각은_기본으로_끄고_환경변수로_켠다(monkeypatch):
    monkeypatch.delenv("GENUI_THINKING", raising=False)
    assert ui.thinking_setting() == {"type": "between_tools"}
    monkeypatch.setenv("GENUI_THINKING", "adaptive")
    assert ui.thinking_setting() is None


REPLY = """비 오는 날엔 실내가 좋아요.
<a2ui>
root = Column([note])
note = Note("박물관은 비가 와도 괜찮아요.", "info", "rain")
</a2ui>"""


def recording(text: str, seen: list):
    async def stream(system: str, turns: list[dict[str, str]], tools=None):
        seen.append((system, turns))
        yield text

    return stream


@pytest.mark.anyio
async def test_답장은_첫_화면과_대화를_보고_짠다(monkeypatch):
    graph = main.builder.compile(checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "plan-1"}}
    monkeypatch.setattr(ui, "claude_text", fake(ROOT_FIRST))
    await graph.ainvoke({"start": INPUT.model_dump(mode="json")}, cfg)

    seen: list = []
    monkeypatch.setattr(ui, "claude_text", recording(REPLY, seen))
    out = [
        c
        async for c in graph.astream(
            {
                "messages": [{"role": "user", "content": "비 오면 어떡해?"}],
                "tray": [{"id": "tofukuji", "name": "도후쿠지"}],
            },
            cfg,
            stream_mode="custom",
        )
    ]
    system, turns = seen[0]
    assert "다시 짠다" in system
    assert [t["role"] for t in turns] == ["user", "assistant", "user"]
    assert json.loads(turns[0]["content"])["wish"] == "단풍이랑 말차"
    assert "tofukuji" in turns[1]["content"]  # 처음 보여 준 화면을 안다
    # 지금 트레이는 마지막 말 끝에 붙여 이번 요청에만 준다
    assert turns[2]["content"].startswith("비 오면 어떡해?")
    assert "1. 도후쿠지 (id: tofukuji)" in turns[2]["content"]
    assert any(c["type"] == "a2ui" for c in out)
    state = await graph.aget_state(cfg)
    assert [m.type for m in state.values["messages"]] == ["human", "ai", "human", "ai"]
    # 대화 기록에는 남지 않는다 — 다음 답장에 옛 트레이가 섞이지 않게
    assert state.values["messages"][2].content == "비 오면 어떡해?"


def test_같은_쪽이_연달아_말하면_한_차례로_합친다():
    from langchain_core.messages import AIMessage, HumanMessage

    turns = reply.to_turns(
        [HumanMessage("상황"), AIMessage("첫 화면"), HumanMessage("하나"), HumanMessage("둘")]
    )
    assert [t["role"] for t in turns] == ["user", "assistant", "user"]
    assert turns[2]["content"] == "하나\n\n둘"


def test_대화가_길면_상황은_두고_오래된_말부터_뺀다():
    from langchain_core.messages import AIMessage, HumanMessage

    history = [HumanMessage("상황"), AIMessage("첫 화면" * 10)]
    for i in range(5):
        history += [HumanMessage(f"질문{i}"), AIMessage(f"답{i}" * 10)]
    history.append(HumanMessage("지금 질문"))
    turns = reply.to_turns(history, budget=60)
    assert turns[0]["content"].startswith("상황")  # 상황은 언제나
    assert turns[-1] == {"role": "user", "content": "지금 질문"}
    sent = "".join(t["content"] for t in turns)
    assert "첫 화면" not in sent and "질문0" not in sent  # 오래된 것부터 빠진다
    assert "답4" in sent
    assert all(a["role"] != b["role"] for a, b in zip(turns, turns[1:], strict=False))


def test_트레이가_비었으면_비었다고_알린다():
    turns = reply.with_tray([{"role": "user", "content": "어디 갈까?"}], [])
    assert turns[0]["content"] == "어디 갈까?\n\n[지금 트레이] 비어 있음"


def test_트레이는_사용자_말에만_붙인다():
    turns = [{"role": "assistant", "content": "답"}]
    assert reply.with_tray(turns, []) == turns
