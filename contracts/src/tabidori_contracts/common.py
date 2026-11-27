"""여러 도메인이 같이 쓰는 모양."""

from typing import Literal

from pydantic import BaseModel, Field

TravelMode = Literal["walk", "car", "transit"]
"""이동수단. 자전거는 일본 구간 경로를 주는 API 가 없어 뺐다."""


class ErrorResponse(BaseModel):
    """오류 응답. FastAPI 기본 오류(`HTTPException`)와 같은 모양이다."""

    detail: str = Field(
        description="사람이 읽는 한국어 오류 문장", examples=["확인 카드에 먼저 답해 주세요"]
    )
