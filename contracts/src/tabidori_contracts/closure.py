"""임시휴무 확인(Loop A) 결과."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Badge = Literal["red", "orange", "blue", "green", "yellow", "white"]
"""배지. 판정 종류 × 확인 경로의 고정 매핑으로 서버가 정한다.
값은 DB(`loop_a_results.badge`)와 같다.

| 값 | 화면 | 뜻 |
| --- | --- | --- |
| red | 🔴 | 그날 전면 휴관 공지 |
| orange | 🟠 | 일부 시설 · 시간대만 휴관 |
| blue | 🔵 | 원래 쉬는 날인데 특별 개관 |
| green | 🟢 | 공식 페이지에서 예외 공지 없음 확인 |
| yellow | 🟡 | 공식 페이지가 아닌 검색으로만 「예외 없음」 확인 |
| white | ⚪ | 근거를 찾지 못함 |
"""


class ClosureCheck(BaseModel):
    """한 장소의 그날 임시휴무 확인 상태."""

    status: Literal["checking", "done", "failed"] = Field(
        description="checking = 확인 중(배지 없음) · done = 끝남 · failed = 실패(배지 white)"
    )
    badge: Badge | None = Field(default=None, description="status 가 checking 이면 비어 있다")
    quote: str | None = Field(default=None, description="공식 공지에서 원문 대조를 통과한 인용")
    source_url: str | None = Field(default=None, description="근거 페이지 주소")
    checked_at: datetime | None = Field(
        default=None, description="확인이 끝난 시각. 24시간 안이면 다시 쓰인다"
    )
