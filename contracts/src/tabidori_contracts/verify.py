"""검증 · 확정 응답."""

import datetime as dt
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from tabidori_contracts.common import TravelMode
from tabidori_contracts.plans import PlanResponse

ViolationType = Literal["closed_day", "after_closing", "over_end_time", "rain_outdoor"]
"""하드 제약. closed_day 휴관일 충돌 · after_closing 마감 후 도착 ·
over_end_time 마감 시각 초과 · rain_outdoor 비 올 때 실외."""


class Violation(BaseModel):
    type: ViolationType
    place_id: str | None = Field(
        default=None, description="일정 전체 위반(마감 시각 초과)이면 비어 있다"
    )
    message: str = Field(description="화면에 보이는 한국어 설명")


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


class Pattern(BaseModel):
    kind: Literal["mine", "A", "B"] = Field(
        description="mine = 내 순서 · A = 가까운 곳부터 · B = 일찍 닫는 곳부터"
    )
    stops: list[Stop]
    legs: list[Leg]
    violations: list[Violation]
    total_move_min: int
    end_at: dt.time = Field(description="마지막 스팟을 떠나는 시각")


class VerifyResult(BaseModel):
    plan_id: UUID
    verified_at: dt.datetime
    tray_version: int = Field(description="이 결과를 낸 트레이 버전")
    patterns: list[Pattern] = Field(description="mine 은 항상 있고 A · B 는 순서가 다를 때만")
    bottleneck: str | None = Field(default=None, description="가장 문제인 곳 한 줄")


class ConfirmResponse(BaseModel):
    plan: PlanResponse
    calendar_url: str = Field(description="Google 캘린더에 일정을 넣는 링크")
