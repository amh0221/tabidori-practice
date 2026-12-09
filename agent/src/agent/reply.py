# 설계: notes/generative-ui.md
"""답장 — 첫 화면 뒤 사용자가 쓴 말에 旅鳥가 말로 답하고, 필요하면 화면을 다시 짠다."""

from collections.abc import Sequence

from langchain_core.messages import BaseMessage

from agent import ui
from tabidori_contracts.graph import TraySpot

ROLE = (
    """너는 일본 소도시 여행 어드바이저다. 첫 화면을 보여 준 뒤 사용자와 대화를 이어 간다.
- 첫 번째 사용자 메시지는 상황(지역 · 날짜 · 큐레이션 spots · facts)이다.
  그 뒤는 사용자가 쓴 말이다.
- 네가 전에 보낸 답에는 그때 짠 화면(<a2ui> 블록)이 들어 있다. 무엇을 보여 줬는지 거기서 안다.
- 화면을 바꿔야 하면 블록 하나로 화면 전체를 처음부터 다시 짠다. 새 화면이 지금 화면을 갈아 끼운다.
- 말로 충분하면 블록 없이 답한다. 그러면 지금 화면이 그대로 남는다.
- 블록 밖의 말은 대화 말풍선에 나온다. 한두 문장으로 짧게.
- 마지막 사용자 말 끝의 [지금 트레이]는 사용자가 담은 스팟과 순서다.
  담은 곳은 대화 기록이 아니라 이것으로 안다.
- [찾아 둔 장소]는 앞 답장에서 find_places 로 확인한 곳이다. 그 id 는 다시 찾지 않고 쓴다.
"""
    + ui.RULES
)

_ROLE_OF = {"human": "user", "ai": "assistant"}


def system_prompt() -> str:
    return ui.system_prompt(ROLE)


# 9/21 결정: 대화가 아무리 길어도 최근 약 20,000토큰만 보낸다.
# 비용 · 지연의 최후 안전판이라 평소에는 걸리지 않는 크기다.
# 토큰을 세려면 API 를 한 번 더 불러야 해서 글자 수로 어림한다 — 한국어는 글자당 1토큰 안팎이다
CONTEXT_BUDGET = 20_000


def to_turns(history: Sequence[BaseMessage], budget: int = CONTEXT_BUDGET) -> ui.Turns:
    """대화 기록 → Claude 에게 보낼 차례.

    맨 앞 상황(일정 · 후보 · 사실)은 언제나 보내고, 나머지는 최근 것부터 예산만큼만 담는다.
    같은 쪽이 연달아 말하면(앞 답장이 실패했거나 중간을 잘랐을 때) 한 차례로 합친다.
    """
    said = [
        {"role": role, "content": m.content}
        for m in history
        if (role := _ROLE_OF.get(m.type)) and isinstance(m.content, str) and m.content.strip()
    ]
    if not said:
        return []
    head, rest = said[0], said[1:]
    kept: ui.Turns = []
    used = len(head["content"])
    for t in reversed(rest):
        # 마지막 말(지금 사용자가 쓴 말)은 예산과 상관없이 담는다
        if kept and used + len(t["content"]) > budget:
            break
        kept.append(t)
        used += len(t["content"])
    turns: ui.Turns = []
    for t in [head, *reversed(kept)]:
        if turns and turns[-1]["role"] == t["role"]:
            turns[-1]["content"] += "\n\n" + t["content"]
        else:
            turns.append(dict(t))
    return turns


def tray_note(tray: Sequence[TraySpot]) -> str:
    if not tray:
        return "[지금 트레이] 비어 있음"
    lines = [f"{n}. {t.name} (id: {t.id})" for n, t in enumerate(tray, 1)]
    return "[지금 트레이] 담은 순서\n" + "\n".join(lines)


def with_tray(turns: ui.Turns, tray: Sequence[TraySpot], found: str = "") -> ui.Turns:
    """마지막 사용자 말 끝에 지금 트레이(와 찾아 둔 장소)를 붙인다.
    이번 요청에만 — 대화 기록에는 남기지 않는다."""
    if not turns or turns[-1]["role"] != "user":
        return turns
    last = dict(turns[-1])
    last["content"] = "\n\n".join(x for x in (last["content"], tray_note(tray), found) if x)
    return [*turns[:-1], last]


async def compose(
    history: Sequence[BaseMessage],
    emit: ui.Emit,
    text: ui.ClaudeText | None = None,
    tray: Sequence[TraySpot] = (),
    found: str = "",
    tools: ui.Tools | None = None,
) -> str:
    """대화 기록과 지금 트레이를 보고 답장을 짜서 내보내고, Claude 가 쓴 글자를 돌려준다."""
    turns = with_tray(to_turns(history), tray, found)
    return await ui.stream_ui(system_prompt(), turns, emit, text, tools)
