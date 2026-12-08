from fastapi import APIRouter, Request, Response

from app.core.anon_session import read_anon_id
from app.core.db import DbSession
from app.core.login_session import clear_login_cookie
from app.core.stub import err
from app.domains.me import service
from app.domains.me.deps import CurrentUser, LoggedInUser
from app.domains.plans import service as plans_service
from tabidori_contracts.plans import MyPlansResponse
from tabidori_contracts.users import MeResponse

router = APIRouter(prefix="/api/me", tags=["계정 · 마이페이지"])


@router.get("", summary="로그인한 사람 정보", response_model=MeResponse)
def me(user: CurrentUser) -> MeResponse:
    """로그인하지 않아도 200 으로 답한다(익명이면 user 가 비어 있음).
    「모름」은 오류가 아니라 정상 상태라서다."""
    return service.me_response(user)


@router.delete("", summary="탈퇴", status_code=204, responses={401: err("로그인 필요")})
def delete_me(user: LoggedInUser, db: DbSession, response: Response) -> None:
    """계정과 그 계정의 일정을 함께 지운다.
    Agent Server 의 채팅 스레드 삭제는 채팅 중계를 붙일 때 함께 한다."""
    service.delete_user(db, user)
    clear_login_cookie(response)


@router.get(
    "/plans",
    summary="내 일정 목록",
    response_model=MyPlansResponse,
    responses={401: err("로그인 필요")},
)
def my_plans(user: LoggedInUser, request: Request, db: DbSession) -> MyPlansResponse:
    """확정 일정과 미확정 초안(최근 수정 순). 이 브라우저에서 로그인 전에 만든 초안도 함께."""
    return plans_service.list_my_plans(db, user.user_id, read_anon_id(request))
