"""일정 요청 · 응답.

칸 이름 `date` 가 타입 `date` 를 가리지 않게 `datetime` 은 모듈째 가져온다(`dt.date`).
클래스 안에서 칸이 만들어진 뒤에는 `date` 가 타입이 아니라 그 칸을 뜻하게 된다.
"""

import datetime as dt
from uuid import UUID

from pydantic import BaseModel, Field

from tabidori_contracts.common import TravelMode


class PlanFilters(BaseModel):
    plan_id: UUID
    date: dt.date | None = Field(description="여행 날짜. 비어 있어도 담기는 된다(검증 때 필요)")
    start_time: dt.time = Field(description="첫 스팟 도착 시각")
    end_time: dt.time | None = Field(
        description="마감 시각. 정하면 「총 소요시간 초과」를 판정한다"
    )
    allowed_modes: list[TravelMode] = Field(description="쓸 수 있는 이동수단. 1개 이상")
    area_id: int | None = Field(description="큐레이션 목록을 거를 여행 지역")


class UpdateFiltersRequest(BaseModel):
    """보낸 칸만 바꾼다. 날짜가 바뀌면 트레이 스팟의 정기휴무를 다시 판정한다."""

    date: dt.date | None = Field(
        default=None, description="검증한 뒤(결과 · 확정 단계)에는 바꿀 수 없다 — 409"
    )
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    allowed_modes: list[TravelMode] | None = Field(default=None, min_length=1)
    area_id: int | None = None
