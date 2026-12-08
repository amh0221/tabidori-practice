"""어드바이저 대화 — 시작 요청과 화면으로 흘려보내는 스트림 조각.

스트림은 SSE 이고 조각마다 `data:` 에 아래 모델 하나가 JSON 으로 실린다. `type` 으로 갈린다.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from tabidori_contracts.ui_parts import UiMessage


class StartChatRequest(BaseModel):
    """착지 때 대화를 시작한다. 지역 · 날짜 · 이동수단은 일정에 이미 있어 서버가 읽는다."""

    wish: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="일정표의 「하고 싶은 것」 칸. 비어 있으면 지역만으로 첫 제안을 한다",
    )


class SendMessageRequest(BaseModel):
    """착지 뒤 旅鳥에게 보내는 답장."""

    text: str = Field(min_length=1, max_length=500, description="사용자가 쓴 말")


class A2uiEvent(BaseModel):
    """화면 부품 메시지. 받은 순서대로 렌더러에 쌓는다."""

    type: Literal["a2ui"] = "a2ui"
    message: UiMessage


class SayEvent(BaseModel):
    """부품 밖에서 어드바이저가 하는 말의 글자 조각. 받는 대로 이어 붙인다."""

    type: Literal["say"] = "say"
    text: str


class ErrorEvent(BaseModel):
    """더 이어 갈 수 없다. 이미 받은 부품은 그대로 두고 이 문장을 보여 준다."""

    type: Literal["error"] = "error"
    detail: str = Field(description="사람이 읽는 한국어 문장")


class EndEvent(BaseModel):
    """스트림 끝. 이 뒤로는 조각이 오지 않는다."""

    type: Literal["end"] = "end"


ChatEvent = Annotated[A2uiEvent | SayEvent | ErrorEvent | EndEvent, Field(discriminator="type")]
