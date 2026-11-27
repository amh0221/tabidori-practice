"""임시휴무 다시 확인 요청 · 응답."""

from pydantic import BaseModel, Field

from tabidori_contracts.closure import ClosureCheck


class RecheckRequest(BaseModel):
    place_ids: list[str] | None = Field(
        default=None, description="다시 확인할 장소. 비우면 트레이 전체"
    )


class RecheckItem(BaseModel):
    place_id: str
    closure: ClosureCheck = Field(
        description="방금 시작했으면 checking. 결과는 실시간 알림(events)으로 온다"
    )


class RecheckResponse(BaseModel):
    items: list[RecheckItem]
    remaining: int = Field(description="이 일정에서 남은 확인 횟수(일정당 30회)")
