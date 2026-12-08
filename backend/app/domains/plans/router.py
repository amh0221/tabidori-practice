from fastapi import APIRouter, Request, Response

from app.core.anon_session import issue_anon_cookie
from app.core.db import DbSession
from app.core.stub import err
from app.domains.plans import service
from app.domains.plans.deps import OwnedPlan
from tabidori_contracts.plans import (
    CreatePlanRequest,
    PlanFilters,
    PlanResponse,
    ReviseRequest,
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
    summary="필터 바꾸기",
    response_model=PlanFilters,
    responses={
        400: err("없는 여행 지역"),
        404: NOT_MINE,
        409: err("확정된 일정 · 검증 중 · 검증한 뒤에 날짜를 바꾸려 함"),
    },
)
def update_filters(plan: OwnedPlan, body: UpdateFiltersRequest, db: DbSession) -> PlanFilters:
    """날짜 · 첫 스팟 도착 시각 · 마감 시각 · 이동수단 · 도시 필터. **보낸 칸만** 바꾼다.

    트레이의 그날 휴무 배지는 트레이를 불러올 때 날짜로 다시 판정한다. 임시휴무 확인은 자동으로
    시작하지 않고 화면이 [지금 확인]을 띄운다(비용). 결과 단계에서 시각 · 이동수단을 바꾸면
    지난 검증으로는 확정할 수 없어 편집 단계로 돌아간다.
    """
    return service.update_filters(db, plan, body)


@router.delete(
    "/{plan_id}",
    summary="초안 삭제",
    status_code=204,
    responses={404: NOT_MINE, 409: err("확정된 일정 · 검증 중")},
)
def delete_plan(plan: OwnedPlan, db: DbSession) -> None:
    """마이페이지에서 초안을 지운다. 트레이도 함께 지워진다."""
    service.delete_draft(db, plan)


@router.post(
    "/{plan_id}/revise",
    summary="확정 일정 수정하기",
    response_model=PlanResponse,
    status_code=201,
    responses={
        404: NOT_MINE,
        409: err("확정되지 않은 일정 · 수정 중인 초안이 이미 있는데 mode 를 고르지 않음"),
    },
)
def revise_plan(plan: OwnedPlan, db: DbSession, body: ReviseRequest | None = None) -> PlanResponse:
    """확정본을 복사해 새 초안(결과 단계)을 만든다. 확정본 하나당 수정 중인 초안은 하나 —
    이미 있으면 「이어서 수정(continue) / 처음부터 다시(restart)」를 고르게 한다.
    새 초안을 확정하면 원래 확정본을 대신한다."""
    return service.to_response(db, service.revise(db, plan, body.mode if body else None))
