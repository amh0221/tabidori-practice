from uuid import UUID

from fastapi import APIRouter

from app.core.stub import NOT_YET, err, not_implemented
from tabidori_contracts.loop_a import RecheckRequest, RecheckResponse

router = APIRouter(prefix="/api/plans/{plan_id}", tags=["임시휴무 확인"])


@router.post(
    "/recheck",
    summary="[견본] 임시휴무 다시 확인",
    response_model=RecheckResponse,
    status_code=202,
    responses={
        **NOT_YET,
        400: err("일정에 날짜가 없음 — 그날의 공지를 확인하므로 날짜가 필요"),
        404: err("일정이 없거나 내 일정이 아님"),
        429: err("이 일정의 확인 횟수(30회)를 다 씀"),
    },
)
async def recheck(plan_id: UUID, body: RecheckRequest) -> RecheckResponse:
    """[지금 확인]. 24시간 재사용을 건너뛰고 다시 확인한다. 같은 장소 · 날짜를 누가 이미 확인 중이면
    새로 시작하지 않고 그 확인에 합류한다.
    확인은 수십 초 걸려서 바로 202 로 답하고 결과는 실시간 알림으로 보낸다."""
    not_implemented()


@router.get("/events", summary="[구현 전] 실시간 알림 (SSE)", responses=NOT_YET)
async def events(plan_id: UUID) -> None:
    """이 일정의 배지 바뀜 · 확인 진행 상황을 서버가 계속 보내는 스트림(Server-Sent Events)."""
    not_implemented()
