from uuid import UUID

from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented

router = APIRouter(prefix="/api/plans/{plan_id}", tags=["검증 · 확정"])


@router.post("/verify", summary="[구현 전] 검증하기", responses=NOT_YET)
async def verify(plan_id: UUID) -> None:
    """이동시간 · 영업시간 · 날씨 · 임시휴무를 모아 방문 순서를 계산한다.
    진행 체크리스트를 스트림(SSE)으로 보낸다.
    두 탭이 동시에 눌러도 한쪽만 시작한다. 첫 검증이면 여행 팁도 만든다."""
    not_implemented()


@router.get("/result", summary="[구현 전] 검증 결과", responses=NOT_YET)
async def get_result(plan_id: UUID) -> None:
    """패턴 ①②③, 구간별 이동시간 · 도착 시각, 위반 목록, 병목.
    이동시간은 30분만 보관(약관)하므로 지나면 다시 계산한다.

    **미정:** 결과 화면을 새로 설계하면서 모양이 바뀔 수 있다.
    """
    not_implemented()


@router.post("/confirm", summary="[구현 전] 확정하기", responses=NOT_YET)
async def confirm(plan_id: UUID) -> None:
    """로그인이 필요하다. 익명 일정을 계정으로 옮기고 확정한다.
    위반이 남아 있으면 감수한 채로 확정한다.
    [수정하기]로 만든 초안이면 옛 확정본을 지운다."""
    not_implemented()
