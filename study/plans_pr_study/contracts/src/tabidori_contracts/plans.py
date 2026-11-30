"""일정 요청 · 응답.

칸 이름 `date` 가 타입 `date` 를 가리지 않게 `datetime` 은 모듈째 가져온다(`dt.date`).
클래스 안에서 칸이 만들어진 뒤에는 `date` 가 타입이 아니라 그 칸을 뜻하게 된다.
"""

# [공부용] 이 파일은 팀에 올리지 않아요. 올릴 땐 plans_pr.zip의 파일을 쓰세요.

import datetime as dt  # 날짜 · 시각 타입 (dt.date, dt.time, dt.datetime)
from typing import Literal  # 정해진 값 몇 개만 허용할 때 씀 (이번에 추가)
from uuid import UUID  # 일정 번호 타입 (겹치지 않는 긴 번호)

from pydantic import BaseModel, Field  # BaseModel: 모양의 틀, Field: 칸 설명 · 기본값 · 범위

from tabidori_contracts.common import TravelMode  # 이동수단: walk · car · transit (팀이 만든 것)
from tabidori_contracts.tray import TrayResponse  # 트레이 전체 모양 (팀이 만든 것, 이번에 추가)

PlanStage = Literal["input", "verifying", "result", "confirmed"]  # 일정 단계 4개만 허용 (이번에 추가)
"""일정 단계. input 편집 · verifying 검증 중 · result 결과 · confirmed 확정."""


# ── 여기부터 두 클래스는 원래 develop에 있던 것 (안 바꿈) ──
class PlanFilters(BaseModel):  # 필터 (필터 바꾸기 응답, 일정 응답 안에도 들어감)
    plan_id: UUID  # 일정 번호 (*필수)
    date: dt.date | None = Field(description="여행 날짜. 비어 있어도 담기는 된다(검증 때 필요)")  # (*필수, 값은 None 가능)
    start_time: dt.time = Field(description="첫 스팟 도착 시각")  # (*필수)
    end_time: dt.time | None = Field(
        description="마감 시각. 정하면 「총 소요시간 초과」를 판정한다"
    )  # (*필수, 값은 None 가능)
    allowed_modes: list[TravelMode] = Field(description="쓸 수 있는 이동수단. 1개 이상")  # (*필수)
    area_id: int | None = Field(description="큐레이션 목록을 거를 여행 지역")  # (*필수, 값은 None 가능)


class UpdateFiltersRequest(BaseModel):  # 필터 바꾸기 요청 (보낸 칸만 바꿈)
    """보낸 칸만 바꾼다. 날짜가 바뀌면 트레이 스팟의 정기휴무를 다시 판정한다."""

    date: dt.date | None = Field(
        default=None, description="검증한 뒤(결과 · 확정 단계)에는 바꿀 수 없다 — 409"
    )
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    allowed_modes: list[TravelMode] | None = Field(default=None, min_length=1)
    area_id: int | None = None


# ── 여기부터 이번에 추가한 것 ──
class CreatePlanRequest(BaseModel):  # 일정 만들기 요청 Body
    """착지할 때 시작 화면(종이 일정표)에 적은 값으로 일정을 만든다. 모두 비워도 된다."""

    area_id: int | None = Field(default=None, description="여행 지역")  # 지역 번호, 안 주면 None
    date: dt.date | None = Field(default=None, description="여행 날짜")  # 날짜, 안 주면 None
    allowed_modes: list[TravelMode] = Field(  # 이동수단 목록
        default=["walk", "transit"],  # 안 주면 도보 · 전철 (기본값)
        min_length=1,  # 보낼 땐 1개 이상 (빈 목록이면 422)
        description="쓸 수 있는 이동수단. 안 주면 도보 · 전철",
    )


class VerifySummary(BaseModel):  # 마지막 검증 요약 (일정 응답 안에 들어감)
    verified_at: dt.datetime = Field(description="마지막으로 검증한 시각")  # 날짜 + 시각 (*필수)
    violation_count: int = Field(ge=0, description="내 순서의 위반 수")  # 0 이상 숫자 (*필수)


class PlanResponse(BaseModel):  # 일정 하나 (일정 만들기 · 불러오기 응답)
    """일정 하나. 다시 열었을 때 화면을 통째로 복원하는 데 쓴다."""

    plan_id: UUID = Field(description="일정 ID = 채팅 스레드 ID")  # 일정 번호 (*필수)
    stage: PlanStage  # 지금 단계: 위에서 정한 4개 중 하나 (*필수)
    filters: PlanFilters  # 날짜 · 시각 · 이동수단 · 지역 (위 클래스를 그대로 담음) (*필수)
    tray: TrayResponse  # 트레이 전체 (tray.py의 모양을 그대로 담음) (*필수)
    last_verify: VerifySummary | None = Field(default=None, description="검증 전이면 비어 있다")  # 검증 전이면 None
