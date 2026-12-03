from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.core.anon_session import issue_anon_cookie
from app.core.db import DbSession
from app.core.stub import NOT_YET, err, not_implemented
from app.domains.plans import service
from app.domains.plans.deps import OwnedPlan
from tabidori_contracts.plans import (
    CreatePlanRequest,
    PlanFilters,
    PlanResponse,
    UpdateFiltersRequest,
)

router = APIRouter(prefix="/api/plans", tags=["일정"])

NOT_MINE = err("일정이 없거나 내 일정이 아님 — 남의 일정이 있다는 것도 알리지 않게 404")


@router.post(
    "",
    summary="일정 만들기",
    response_model=PlanResponse,
    status_code=201,
    responses={400: err("없는 여행 지역")},
)
def create_plan(
    body: CreatePlanRequest, request: Request, response: Response, db: DbSession
) -> PlanResponse:
    """착지할 때 일정을 만든다. 바로 다음에 화면이 `chat/start` 를 부른다.
    일정 ID = 채팅 스레드 ID.

    로그인 전에는 익명 주인 쿠키(tabidori_anon)로 주인을 정한다. 쿠키가 없으면 새로 만들어
    내려주고(HttpOnly · SameSite=Lax · 서명) plans.anon_session_id 에 저장한다.
    area_id 를 안 보내면 422(착지할 도시가 없음), 없는 지역 번호면 400.
    첫 스팟 도착 시각은 09:00 으로 시작한다.
    """
    anon_id = issue_anon_cookie(request, response)
    plan = service.create_plan(db, anon_id, body)
    return service.to_response(db, plan)


@router.get(
    "/{plan_id}",
    summary="일정 불러오기",
    response_model=PlanResponse,
    responses={404: NOT_MINE},
)
def get_plan(plan: OwnedPlan, db: DbSession) -> PlanResponse:
    """필터 · 트레이 · 단계(편집 · 검증 중 · 결과 · 확정) · 마지막 검증 요약.
    다시 열었을 때 화면 복원용."""
    return service.to_response(db, plan)


@router.patch(
    "/{plan_id}/filters",
    summary="[견본] 필터 바꾸기",
    response_model=PlanFilters,
    responses={
        **NOT_YET,
        404: err("일정이 없거나 내 일정이 아님"),
        409: err("검증한 뒤(결과 · 확정)에 날짜를 바꾸려 함"),
    },
)
async def update_filters(plan_id: UUID, body: UpdateFiltersRequest) -> PlanFilters:
    """날짜 · 첫 스팟 도착 시각 · 마감 시각 · 이동수단 · 도시 필터. **보낸 칸만** 바꾼다.

    날짜가 바뀌면 트레이 스팟의 정기휴무를 다시 판정한다. 임시휴무 확인은 자동으로 시작하지 않고
    화면이 [지금 확인]을 띄운다(비용).
    """
    not_implemented()


@router.delete("/{plan_id}", summary="[구현 전] 초안 삭제", status_code=204, responses=NOT_YET)
async def delete_plan(plan_id: UUID) -> None:
    """마이페이지에서 초안을 지운다. 채팅 스레드도 함께 지운다(스레드 먼저, 성공하면 DB)."""
    not_implemented()


@router.post("/{plan_id}/revise", summary="[구현 전] 확정 일정 수정하기", responses=NOT_YET)
async def revise_plan(plan_id: UUID) -> None:
    """확정본을 복사해 새 초안(결과 단계)을 만든다. 확정본 하나당 수정 중인 초안은 하나 —
    이미 있으면 「이어서 수정 / 처음부터 다시」를 고르게 한다."""
    not_implemented()
