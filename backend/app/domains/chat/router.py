from uuid import UUID

from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented

router = APIRouter(prefix="/api/plans/{plan_id}/chat", tags=["채팅 · 생성형 UI"])


@router.post("", summary="[구현 전] 메시지 보내기", responses=NOT_YET)
async def send_message(plan_id: UUID) -> None:
    """에이전트가 조립한 화면 부품(A2UI 메시지)과 답을 스트림(SSE)으로 돌려준다."""
    not_implemented()


@router.post("/answer", summary="[구현 전] 화면 부품에서 누른 것 보내기", responses=NOT_YET)
async def answer(plan_id: UUID) -> None:
    """확인 카드의 「이 곳이 맞나요?」 답, 칩 고르기, 달력 날짜 등.
    멈춰 있던 에이전트를 이어서 실행한다.

    **미정:** 생성형 UI 부품의 이벤트 모양을 정하면서 바뀔 수 있다.
    """
    not_implemented()


@router.post("/stop", summary="[구현 전] 멈춤", responses=NOT_YET)
async def stop(plan_id: UUID) -> None:
    """실행 중인 에이전트를 취소한다(Claude 비용 절약). 이미 트레이에 쓴 것은 되돌리지 않는다."""
    not_implemented()
