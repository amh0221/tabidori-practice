"""검증 · 확정 응답."""

import datetime as dt
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from tabidori_contracts.common import TravelMode
from tabidori_contracts.plans import PlanResponse

ViolationRule = Literal["closed_day", "after_close", "over_time", "rain_outdoor"]
"""하드 제약(DB 명세 plans.violations 의 rule). closed_day 휴관일 충돌 ·
after_close 입관 마감(닫기 30분 전) 이후 도착 또는 머무는 동안 닫힘 ·
over_time 마감 시각 초과 · rain_outdoor 비 올 확률 70% 이상인 날 실외."""


class Violation(BaseModel):
    """DB 명세 plans.violations 의 한 줄 그대로: {place_id, rule, detail}."""

    place_id: str | None = Field(
        default=None, description="일정 전체 위반(over_time)이면 비어 있다"
    )
    rule: ViolationRule
    detail: str = Field(description="화면에 보이는 한국어 설명")


class Stop(BaseModel):
    place_id: str
    name: str
    arrive_at: dt.time
    wait_min: int = Field(default=0, description="문 열 때까지 기다린 시간(분)")
    leave_at: dt.time
    dwell_min: int


class Leg(BaseModel):
    from_place_id: str
    to_place_id: str
    mode: TravelMode
    minutes: int
    estimated: bool = Field(description="true 면 경로 API 없이 직선거리로 어림한 값")


PatternKind = Literal["mine", "fastest", "roomiest"]
"""mine = 내 순서 · fastest = 제약을 다 지키는 순서 중 이동이 가장 짧음 ·
roomiest = 제약을 다 지키는 순서 중 문 닫기까지 여유가 가장 큼. 화면 문구는 프론트가 정한다."""


class Pattern(BaseModel):
    kind: PatternKind
    stops: list[Stop]
    legs: list[Leg]
    violations: list[Violation]
    total_move_min: int
    end_at: dt.time = Field(description="마지막 스팟을 떠나는 시각")


class DropSuggestion(BaseModel):
    """「○○를 빼면 이 순서로 돼요」."""

    dropped_place_ids: list[str]
    message: str = Field(description="화면에 보이는 한국어 한 줄")
    pattern: Pattern


class VerifyResult(BaseModel):
    plan_id: UUID
    verified_at: dt.datetime
    tray_version: int = Field(description="이 결과를 낸 트레이 버전")
    patterns: list[Pattern] = Field(
        description=(
            "mine 은 항상 맨 앞. fastest · roomiest 는 제약을 다 지키고, 내 순서와 다르고, "
            "내 순서에 위반이 있거나 이동이 10분 이상 줄 때만"
        )
    )
    has_bottleneck: bool = Field(
        description=(
            "제약 4개를 모두 지키는 순서를 못 찾음. searched_orders 가 false(8곳 이상)면 "
            "「순서를 바꿔도 안 됨」이 아니라 「다른 순서를 찾아보지 않음」이라 단정하지 않는다"
        )
    )
    searched_orders: bool = Field(
        description="다른 순서를 모두 찾아봤는가. 8곳 이상이면 찾지 않아 false"
    )
    bottleneck: str | None = Field(default=None, description="가장 문제인 곳 한 줄")
    drop_suggestion: DropSuggestion | None = Field(
        default=None,
        description=(
            "지킬 순서가 없을 때, 순서로 못 고치는 곳(휴관일 · 비 오는 날 실외)을 빼면 되는 순서"
        ),
    )


class ConfirmResponse(BaseModel):
    plan: PlanResponse
    calendar_url: str = Field(description="Google 캘린더에 일정을 넣는 링크")
