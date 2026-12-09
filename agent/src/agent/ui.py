# 설계: notes/generative-ui.md · notes/place-search.md
"""화면 짜기 공통 — Claude 가 카탈로그 부품으로 조립하고, SDK 파서가 끊어 읽어 메시지로 바꾼다.

첫 화면(first_view)과 답장(reply)이 같은 길을 쓴다. 다른 것은 역할 프롬프트와 대화뿐이다.
Claude 는 스팟 id 와 이유만 쓴다. 이름 · 사진 · 휴무 · 날씨는 웹서버가 데이터 모델로 붙인다.
"""

import logging
import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from a2ui.processor.catalog_config import CatalogConfig
from a2ui.processor.generator import A2uiGenerator
from anthropic import AsyncAnthropic

from tabidori_contracts.graph import A2uiChunk, ProblemChunk, SayChunk
from tabidori_contracts.ui_parts import A2UI_VERSION, CATALOG, CATALOG_ID

RULES = """- 스팟은 spots(팀이 조사한 큐레이션)의 id 나 find_places 로 확인한 id 만 쓴다.
  id 를 지어내지 않는다.
- 사용자에게 맞는 곳이 spots 에 있으면 먼저 쓴다. 없거나 모자라면 네가 아는 실제 장소를
  find_places 로 확인해서 쓴다.
  지도에 없거나 근처에 없다고 나온 곳은 말없이 뺀다(뺐다고 말하지 않는다).
- find_places 가 실패하면 "지금은 장소를 찾을 수 없어요"라고 한마디 하고 spots 로만 짠다.
- find_places 는 화면 블록을 쓰기 전에 부른다. 블록을 쓰기 시작한 뒤에는 부르지 않는다.
- 블록 밖의 말은 전부 사용자에게 건네는 말이다(해요체). 일하는 과정을 보고하지 않는다.
  "확인하겠습니다" "확인됐습니다" "물어보겠습니다" 같은 말도,
  spots · wish · id · 도구 · 큐레이션 같은 안쪽 말도 쓰지 않는다.
  도구를 부르기 전에는 "어울리는 곳을 찾아볼게요" 한마디까지만.
- 스팟 이름은 한국어로만 쓴다(로마자를 섞지 않는다).
  일본 이름의 한국어 표기가 헷갈리면 널리 쓰는 표기로.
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


@dataclass(frozen=True)
class Tools:
    """Claude 가 부를 수 있는 도구. run 은 (결과 글, 실패인가)를 돌려준다."""

    specs: list[dict[str, Any]]
    run: Callable[[str, dict[str, Any]], Awaitable[tuple[str, bool]]]


ClaudeText = Callable[[str, Turns, Tools | None], AsyncIterator[str]]

# 한 번 답할 때 도구를 부르는 차례 상한. 이 차례가 지나면 도구 없이 답을 끝내게 한다
MAX_TOOL_ROUNDS = 2


log = logging.getLogger(__name__)

# 프롬프트로 일러도 Claude 가 일하는 과정을 말풍선에 쓸 때가 있다(12/08 실측 3번:
# 「wish가 비어 있으니 … 짭니다」 「spots가 비어 있으니 … 확인하겠습니다」).
# 안쪽 말이 든 줄은 코드가 뺀다
_INNER = re.compile(
    r"(?<![A-Za-z])(spots?|wish|facts?|id|ids|find_places|a2ui|root|today)(?![A-Za-z])"
    r"|큐레이션|도구를|도구로",
    re.IGNORECASE,
)


class SayGuard:
    """블록 밖 글자를 줄 단위로 모아, 안쪽 말이 든 줄은 버리고 나머지만 넘긴다.

    글자는 조각으로 오므로 줄이 끝날 때까지 모은다. 부품이 오기 전에는 모은 것을 먼저 내보내
    말과 부품의 순서가 바뀌지 않게 한다.
    """

    def __init__(self) -> None:
        self._line = ""

    def feed(self, text: str) -> list[str]:
        self._line += text
        out: list[str] = []
        while "\n" in self._line:
            line, self._line = self._line.split("\n", 1)
            out += self._judge(line + "\n")
        return out

    def flush(self) -> list[str]:
        line, self._line = self._line, ""
        return self._judge(line) if line else []

    @staticmethod
    def _judge(line: str) -> list[str]:
        if _INNER.search(line):
            log.warning("말풍선에서 안쪽 말이 든 줄을 뺌: %s", line.strip())
            return []
        return [line]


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


async def claude_text(system: str, turns: Turns, tools: Tools | None = None) -> AsyncIterator[str]:
    """Claude 응답 글자를 받는 대로 넘긴다. 테스트는 이 함수를 가짜로 바꾼다.

    도구를 부르면 결과를 붙여 다시 묻는다. 차례가 바뀌어도 글자는 한 줄기로 이어서 넘긴다.
    """
    client = AsyncAnthropic()
    extra: dict[str, Any] = {}
    if thinking := thinking_setting():
        extra["thinking"] = thinking
    messages: list[dict[str, Any]] = [dict(t) for t in turns]
    wrote = False
    for round_no in range(MAX_TOOL_ROUNDS + 1):
        if tools:
            extra["tools"] = tools.specs
            # 상한에 닿으면 못 부르게만 한다.
            # 도구 정의는 그대로 둔다 — 기록에 도구 호출이 있으면 정의가 있어야 한다
            if round_no == MAX_TOOL_ROUNDS:
                extra["tool_choice"] = {"type": "none"}
        async with client.messages.stream(
            model=os.environ.get("CHAT_MODEL") or "claude-sonnet-5-5",
            max_tokens=4000,
            system=system,
            messages=messages,
            **extra,
        ) as stream:
            first = True
            async for chunk in stream.text_stream:
                if first and wrote:
                    # 도구 앞에서 한 말과 뒤에 이어 쓴 말이 붙지 않게
                    yield "\n"
                first, wrote = False, True
                yield chunk
            final = await stream.get_final_message()
        if not tools or final.stop_reason != "tool_use":
            return
        results = []
        for block in final.content:
            if block.type == "tool_use":
                out, failed = await tools.run(block.name, dict(block.input))
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": out,
                        "is_error": failed,
                    }
                )
        messages.append({"role": "assistant", "content": final.content})
        messages.append({"role": "user", "content": results})


async def stream_ui(
    system: str,
    turns: Turns,
    emit: Emit,
    text: ClaudeText | None = None,
    tools: Tools | None = None,
) -> str:
    """Claude 출력을 끊어 읽어, 메시지가 하나 준비될 때마다 emit 으로 내보낸다.

    돌려주는 것은 Claude 가 쓴 글자 그대로.
    대화 기록에 남겨 다음 답장이 무엇을 보여 줬는지 알게 한다.
    """
    proc = processor()
    stream = proc.open_stream(state=proc.create_state(), after_rejected_block="continue")
    source = (text or claude_text)(system, turns, tools)
    raw: list[str] = []
    guard = SayGuard()

    def say(lines: list[str]) -> None:
        for line in lines:
            emit(SayChunk(text=line).model_dump())

    def send(parts: list) -> None:
        for p in parts:
            if hasattr(p, "a2ui"):
                say(guard.flush())
                for m in p.a2ui:
                    message = m.model_dump(by_alias=True, exclude_none=True, mode="json")
                    emit(A2uiChunk(message=message).model_dump())
            elif hasattr(p, "error"):
                emit(ProblemChunk(detail=str(p.error)).model_dump())
            elif said := getattr(p, "text", ""):
                # 블록 밖 글자는 조각으로 온다 — 공백도 그대로 둬야 이어 붙였을 때 맞다
                say(guard.feed(said))

    async for chunk in source:
        raw.append(chunk)
        send(stream.feed(chunk))
    send(stream.close())
    say(guard.flush())
    return "".join(raw)
