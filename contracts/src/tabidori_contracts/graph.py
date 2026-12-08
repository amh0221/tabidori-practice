"""웹서버 ↔ 에이전트 그래프 사이에서 오가는 값. 브라우저는 보지 않는다."""

import datetime as dt
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from tabidori_contracts.common import TravelMode
from tabidori_contracts.ui_parts import Facts, SpotView


class SpotCandidate(BaseModel):
    """Claude 에게 보여 주는 큐레이션 후보.
    그 밖의 스팟은 그래프가 장소 검색으로 확인한 것만 쓴다."""

    id: str
    name: str
    tags: list[str] = Field(default_factory=list)
    indoor: bool


class TraySpot(BaseModel):
    """지금 트레이에 담긴 스팟 하나. 답장 때 Claude 에게 담은 순서대로 준다."""

    id: str = Field(description="Google 장소 ID — 후보 spots 의 id 와 같다")
    name: str


class FirstViewInput(BaseModel):
    """착지 직후 첫 화면을 짜는 데 필요한 것. 웹서버가 일정 · 후보 · 사실을 모아 넘긴다."""

    area: str = Field(description="지역 이름")
    area_id: int = Field(description="지역 번호. 그래프가 장소를 찾을 때 이 지역 근처부터 본다")
    area_center: tuple[float, float] | None = Field(
        default=None,
        description="지역 착지 좌표(위도, 경도). 장소 검색 결과가 여기서 너무 멀면 버린다",
    )
    date: dt.date | None = None
    today: dt.date = Field(description="오늘(UTC+9). 날짜가 없을 때 계절을 이걸로 가늠한다")
    modes: list[TravelMode]
    wish: str | None = None
    spots: list[SpotCandidate]
    facts: Facts = Field(default_factory=Facts)


class A2uiChunk(BaseModel):
    type: Literal["a2ui"] = "a2ui"
    message: dict[str, Any] = Field(description="SDK 가 만든 A2UI 메시지 그대로. 웹서버가 검사한다")


class SayChunk(BaseModel):
    """블록 밖 말의 글자 조각. 받는 쪽이 이어 붙인다."""

    type: Literal["say"] = "say"
    text: str


class FoundChunk(BaseModel):
    """그래프가 장소 검색으로 확인한 스팟.
    웹서버가 화면 데이터에 더하고 이름을 장소 이름 표에 남긴다.

    화면 블록보다 먼저 온다 — 카드가 이 스팟을 가리키기 전에 데이터가 있어야 걸러지지 않는다.
    """

    type: Literal["found"] = "found"
    spots: dict[str, SpotView] = Field(description="Google 장소 ID → 카드가 그리는 정보")


class ProblemChunk(BaseModel):
    """SDK 가 받지 않은 블록. 화면에는 보내지 않고 기록만 한다."""

    type: Literal["problem"] = "problem"
    detail: str


GraphChunk = Annotated[
    A2uiChunk | SayChunk | FoundChunk | ProblemChunk, Field(discriminator="type")
]
"""그래프가 custom 스트림으로 내보내는 조각."""
