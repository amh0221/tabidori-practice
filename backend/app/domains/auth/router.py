from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented

router = APIRouter(prefix="/api/auth", tags=["로그인"])


@router.get("/google/login", summary="[구현 전] Google 로그인 시작", responses=NOT_YET)
async def google_login() -> None:
    """Google 로그인 화면으로 보낸다(openid · email 만)."""
    not_implemented()


@router.get("/google/callback", summary="[구현 전] Google 로그인 결과 받기", responses=NOT_YET)
async def google_callback() -> None:
    """계정을 만들거나 찾고 서명된 세션 쿠키를 준다.
    이메일은 바뀔 수 있어 Google 계정 식별자로 찾는다."""
    not_implemented()


@router.post("/logout", summary="[구현 전] 로그아웃", status_code=204, responses=NOT_YET)
async def logout() -> None:
    not_implemented()
