"""B안: 자체 스키마. contracts/ui_parts.py 에 들어갈 모양 — 화면 = 부품 목록(위에서 아래로)."""

from typing import Literal

from pydantic import BaseModel, Field


class Note(BaseModel):
    """어드바이저가 종이에 적는 짧은 한마디."""

    part: Literal["note"] = "note"
    text: str = Field(
        description="한두 문장. 영업시간 · 휴무 · 날씨 같은 사실은 쓰지 않는다(카드가 보여 준다)"
    )
    tone: Literal["info", "caution"] = "info"


class SpotPick(BaseModel):
    spot_id: str = Field(description="주어진 spots 의 id 그대로")
    reason: str = Field(description="이 사람에게 왜 맞는지 한 문장(사용자가 쓴 말을 살려서)")


class SpotCards(BaseModel):
    """스팟 후보 카드 묶음(가로로 나란히). 이름 · 사진 · 휴무 표시는 서버가 채운다."""

    part: Literal["spot_cards"] = "spot_cards"
    items: list[SpotPick] = Field(description="1~3개")


class ChoiceChips(BaseModel):
    """칩 묶음으로 묻는다."""

    part: Literal["choice_chips"] = "choice_chips"
    question: str
    options: list[str] = Field(description="2~6개")


class DateAsk(BaseModel):
    """날짜를 묻는 달력 카드. 날짜가 없을 때만 쓴다."""

    part: Literal["date_ask"] = "date_ask"
    question: str = Field(description="왜 날짜가 필요한지 한 문장")


Part = Note | SpotCards | ChoiceChips | DateAsk


class Screen(BaseModel):
    """착지 후 첫 화면. 부품을 위에서 아래로 놓는다."""

    say: str = Field(description="대화창에 남길 한 문장")
    parts: list[Part] = Field(description="1~5개, 위에서 아래 순서")
    focus_spot: str | None = Field(default=None, description="종이새를 보낼 스팟 id. 없으면 null")
