from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented

router = APIRouter(prefix="/api/webhooks", tags=["서버끼리"])


@router.post("/loop-a", summary="[구현 전] 임시휴무 확인 결과 받기", responses=NOT_YET)
async def loop_a_done() -> None:
    """Agent Server 가 확인을 끝내고 결과를 보내는 곳. 브라우저는 부르지 않는다.
    토큰을 확인하고, 같은 실행 결과는 장부에 한 번만 적는다(창을 닫은 경우의 보조 경로)."""
    not_implemented()
