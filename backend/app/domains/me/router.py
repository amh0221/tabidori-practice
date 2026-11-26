from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented
from tabidori_contracts.users import MeResponse

router = APIRouter(prefix="/api/me", tags=["계정 · 마이페이지"])


@router.get("", summary="[견본] 로그인한 사람 정보", response_model=MeResponse, responses=NOT_YET)
async def me() -> MeResponse:
    """로그인하지 않아도 200 으로 답한다(익명이면 user 가 비어 있음).
    「모름」은 오류가 아니라 정상 상태라서다."""
    not_implemented()


@router.delete("", summary="[구현 전] 탈퇴", status_code=204, responses=NOT_YET)
async def delete_me() -> None:
    """계정과 그 계정의 일정 · 채팅 스레드를 함께 지운다."""
    not_implemented()


@router.get("/plans", summary="[구현 전] 내 일정 목록", responses=NOT_YET)
async def my_plans() -> None:
    """확정 일정과 미확정 초안(최근 수정 순)."""
    not_implemented()
