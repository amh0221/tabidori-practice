# 설계: notes/generative-ui.md
"""화면 짜기 공통 — Claude 가 카탈로그 부품으로 조립하고, SDK 파서가 끊어 읽어 메시지로 바꾼다.

첫 화면(first_view)과 답장(reply)이 같은 길을 쓴다. 다른 것은 역할 프롬프트와 대화뿐이다.
Claude 는 스팟 id 와 이유만 쓴다. 이름 · 사진 · 휴무 · 날씨는 웹서버가 데이터 모델로 붙인다.
"""

import os
from collections.abc import AsyncIterator, Callable
from typing import Any

from a2ui.processor.catalog_config import CatalogConfig
from a2ui.processor.generator import A2uiGenerator
from anthropic import AsyncAnthropic

from tabidori_contracts.graph import A2uiChunk, ProblemChunk, SayChunk
from tabidori_contracts.ui_parts import A2UI_VERSION, CATALOG, CATALOG_ID

RULES = """- 스팟은 주어진 spots 의 id 만 쓴다. 지어내지 않는다.
- 휴무 · 날씨 같은 사실은 facts 에 있는 것만 반영한다. 문장으로 쓰지 말고 안내 부품을 놓는다.
- 휴무(closed)인 스팟은 추천하지 않는다.
- 숫자 · 영업시간을 문장에 쓰지 않는다(카드가 보여 준다).
- 계절 그림(벚꽃 · 단풍 · 눈)은 여행 date 의 달에 맞을 때만 붙인다.
  date 가 없으면 today 의 달로 본다.
- 화면은 짧게. 부품은 꼭 필요한 것만.
- 묻는 부품(ChoiceChips · DateAsk)은 화면에 하나만 둔다. 하나를 고르면 그 답으로 화면을 다시 짜므로
  나머지 질문은 답할 틈 없이 사라진다. 더 물을 것은 답을 받은 다음 차례에 묻는다.
- 블록 안에서 root 를 맨 먼저 쓰고, 그다음 위에서부터 보이는 순서대로 부품을 쓴다.
  화면은 받는 대로 그려지므로 이 순서가 곧 사용자가 보는 순서다.
- 부품은 모두 `이름 = 부품(...)` 한 줄로 쓰고 root 에서 이어지게 놓는다.
  이름 없이 부품만 쓰지 않는다.
- 누르는 동작은 Event("이름", {키: 값}) 으로 쓴다."""

Emit = Callable[[dict[str, Any]], None]
Turns = list[dict[str, str]]
"""Claude 에게 보내는 대화. {"role": "user" | "assistant", "content": 글자}."""
ClaudeText = Callable[[str, Turns], AsyncIterator[str]]


def processor():
    return A2uiGenerator([CatalogConfig(CATALOG)]).create_processor(
        {A2UI_VERSION: {"supportedCatalogIds": [CATALOG_ID]}}
    )


def system_prompt(role: str) -> str:
    return role + "\n\n" + processor().prompt_snippet


def thinking_setting() -> dict[str, str] | None:
    """생각 설정. 기본은 between_tools(답 앞의 생각을 끈다) — 12/01 실측에서 첫 부품 0.8초 대 7초,
    깨진 출력 1/6 대 4/6 이었다. adaptive 면 모델 기본(적응형)으로 둔다."""
    mode = os.environ.get("GENUI_THINKING") or "between_tools"
    return None if mode == "adaptive" else {"type": mode}


async def claude_text(system: str, turns: Turns) -> AsyncIterator[str]:
    """Claude 응답 글자를 받는 대로 넘긴다. 테스트는 이 함수를 가짜로 바꾼다."""
    client = AsyncAnthropic()
    extra: dict[str, Any] = {}
    if thinking := thinking_setting():
        extra["thinking"] = thinking
    async with client.messages.stream(
        model=os.environ.get("CHAT_MODEL") or "claude-sonnet-5-5",
        max_tokens=4000,
        system=system,
        messages=turns,
        **extra,
    ) as stream:
        async for chunk in stream.text_stream:
            yield chunk


async def stream_ui(system: str, turns: Turns, emit: Emit, text: ClaudeText | None = None) -> str:
    """Claude 출력을 끊어 읽어, 메시지가 하나 준비될 때마다 emit 으로 내보낸다.

    돌려주는 것은 Claude 가 쓴 글자 그대로.
    대화 기록에 남겨 다음 답장이 무엇을 보여 줬는지 알게 한다.
    """
    proc = processor()
    stream = proc.open_stream(state=proc.create_state(), after_rejected_block="continue")
    source = (text or claude_text)(system, turns)
    raw: list[str] = []

    def send(parts: list) -> None:
        for p in parts:
            if hasattr(p, "a2ui"):
                for m in p.a2ui:
                    message = m.model_dump(by_alias=True, exclude_none=True, mode="json")
                    emit(A2uiChunk(message=message).model_dump())
            elif hasattr(p, "error"):
                emit(ProblemChunk(detail=str(p.error)).model_dump())
            elif said := getattr(p, "text", ""):
                # 블록 밖 글자는 조각으로 온다 — 공백도 그대로 둬야 이어 붙였을 때 맞다
                emit(SayChunk(text=said).model_dump())

    async for chunk in source:
        raw.append(chunk)
        send(stream.feed(chunk))
    send(stream.close())
    return "".join(raw)
