# 설계: notes/generative-ui.md
"""착지 직후 첫 화면. 짜는 길은 ui.py 와 같고, 여기는 역할과 상황 글만 정한다."""

import json

from agent import ui
from tabidori_contracts.graph import FirstViewInput

ROLE = (
    """너는 일본 소도시 여행 어드바이저다. 사용자의 종이새가 지도에 막 내려앉았다.
첫 화면을 짠다 — 이 사람이 다음에 무엇을 하면 좋을지 보이게.
- 사용자가 쓴 말을 살린다. 빠진 정보가 있으면 무엇을 물을지 네가 정한다.
- wish 가 비어 있으면 아직 스팟을 고르지 않는다(SpotCard · MapFocus 없이).
  무엇을 좋아하는지 모르고 고르면 아무에게나 맞는 목록이 된다.
  한마디와, 어떤 하루를 보내고 싶은지 묻는 선택 칩 하나로 짠다.
  칩 항목은 spots 로 실제 고를 수 있는 쪽으로.
"""
    + ui.RULES
)


def system_prompt() -> str:
    return ui.system_prompt(ROLE)


def user_message(inp: FirstViewInput) -> str:
    """Claude 에게 주는 상황. 휴무는 배지 대신 뜻으로 — red 전면 · orange 일부."""
    closures = inp.facts.closures
    body = {
        "area": inp.area,
        "date": inp.date.isoformat() if inp.date else None,
        "today": inp.today.isoformat(),
        "modes": inp.modes,
        "wish": inp.wish,
        "spots": [s.model_dump() for s in inp.spots],
        "facts": {
            "closed": [i for i, b in closures.items() if b == "red"],
            "partly_closed": [i for i, b in closures.items() if b == "orange"],
            "weather": inp.facts.weather,
        },
    }
    return json.dumps(body, ensure_ascii=False)


async def compose(
    inp: FirstViewInput,
    emit: ui.Emit,
    text: ui.ClaudeText | None = None,
    tools: ui.Tools | None = None,
) -> str:
    """첫 화면을 짜서 내보내고, Claude 가 쓴 글자를 돌려준다."""
    turns = [{"role": "user", "content": user_message(inp)}]
    return await ui.stream_ui(system_prompt(), turns, emit, text, tools)
