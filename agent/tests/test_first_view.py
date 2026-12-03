"""첫 화면 — 실제 Claude 출력을 SDK 가 끊어 읽어 메시지로 바꾸는가. Claude 는 부르지 않는다."""

import json
from pathlib import Path

import pytest

from agent import first_view
from agent.main import graph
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
    async def stream(system: str, user: str):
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


def test_동작_칸은_지도_모양이_아니라_Event_로_안내된다():
    # 우리 모델로 감싸면 "Map keys: event" 로 적혀 Claude 가 {event: "..."} 를 썼다(12/01)
    prompt = first_view.system_prompt()
    card = prompt[prompt.index("• SpotCard") : prompt.index("• WeatherNotice")]
    assert "Map keys" not in card


@pytest.mark.anyio
async def test_그래프는_조각을_custom_스트림으로_흘린다(monkeypatch):
    monkeypatch.setattr(first_view, "claude_text", fake(ROOT_FIRST))
    chunks = [
        c
        async for c in graph.astream({"start": INPUT.model_dump(mode="json")}, stream_mode="custom")
    ]
    assert chunks[0]["type"] == "say"
    assert any(c["type"] == "a2ui" for c in chunks)


@pytest.mark.anyio
async def test_입력이_틀리면_그래프가_첫_노드에서_멈춘다():
    with pytest.raises(ValueError):
        await graph.ainvoke({"start": {"area": "교토"}})


def test_생각은_기본으로_끄고_환경변수로_켠다(monkeypatch):
    monkeypatch.delenv("GENUI_THINKING", raising=False)
    assert first_view.thinking_setting() == {"type": "between_tools"}
    monkeypatch.setenv("GENUI_THINKING", "adaptive")
    assert first_view.thinking_setting() is None
