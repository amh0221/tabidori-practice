"""임시휴무 다시 확인 요청 · 응답."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

from tabidori_contracts.closure import Badge, ClosureCheck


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


class LoopAWebhook(BaseModel):
    """Agent Server 가 임시휴무 확인을 끝내고 보내는 결과."""

    place_id: str
    date: dt.date
    status: Literal["done", "failed"]
    badge: Badge | None = None
    kind: (
        Literal["full_closure", "partial_closure", "special_opening", "no_exception", "unknown"]
        | None
    ) = None
    path: Literal["official", "search", "official_recheck"] | None = None
    quote: str | None = None
    rejected_quote: str | None = None
    source_url: str | None = None
    run_id: str | None = None
    thread_id: str | None = None
