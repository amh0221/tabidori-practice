import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.db import DbSession
from app.core.errors import BadRequest, Unavailable
from app.core.login_session import clear_login_cookie, set_login_cookie
from app.core.signing import sign, unsign
from app.core.stub import err
from app.domains.auth.clients import GoogleLoginError, GoogleOAuthClient, get_google_client
from app.domains.me import service as me_service

router = APIRouter(prefix="/api/auth", tags=["로그인"])

Google = Annotated[GoogleOAuthClient, Depends(get_google_client)]
STATE_COOKIE = "tabidori_oauth_state"


def _redirect_uri(request: Request) -> str:
    return str(request.url_for("google_callback"))


def _back_to_app(result: str | None = None) -> RedirectResponse:
    """화면으로 돌려보낸다. 실패했으면 ?login=cancelled · failed 를 붙여 화면이 안내하게."""
    url = settings.frontend_home
    if result is not None:
        url += ("&" if "?" in url else "?") + f"login={result}"
    res = RedirectResponse(url, status_code=302)
    res.delete_cookie(STATE_COOKIE)
    return res


@router.get(
    "/google/login",
    summary="Google 로그인 시작",
    status_code=302,
    responses={302: {"description": "Google 로그인 화면으로"}, 503: err("로그인 키가 없음")},
)
def google_login(request: Request, google: Google) -> RedirectResponse:
    """Google 로그인 화면으로 보낸다(openid · email 만)."""
    if not google.enabled:
        raise Unavailable("Google 로그인 키(GOOGLE_OAUTH_CLIENT_ID · SECRET)가 없어요")
    state = secrets.token_urlsafe(24)
    res = RedirectResponse(google.login_url(_redirect_uri(request), state), status_code=302)
    # 위조 방지: 돌아온 state 가 이 브라우저가 시작한 것인지 확인한다
    res.set_cookie(
        STATE_COOKIE,
        sign(state, "oauth"),
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return res


@router.get(
    "/google/callback",
    summary="Google 로그인 결과 받기",
    status_code=302,
    responses={
        302: {"description": "화면으로 돌아감 (취소 · 실패면 ?login=cancelled · failed)"},
        400: err("state 가 맞지 않음"),
    },
)
def google_callback(
    request: Request,
    db: DbSession,
    google: Google,
    state: Annotated[str, Query()],
    code: Annotated[str | None, Query()] = None,
    error: Annotated[
        str | None, Query(description="Google 이 실패를 알릴 때(예: access_denied)")
    ] = None,
) -> RedirectResponse:
    """계정을 만들거나 찾고 서명된 세션 쿠키를 준다.
    이메일은 바뀔 수 있어 Google 계정 식별자로 찾는다.
    Google 화면에서 [취소]를 누르면 code 없이 error 만 오므로 화면으로 돌려보낸다."""
    if error is not None or code is None:
        return _back_to_app("cancelled")
    if unsign(request.cookies.get(STATE_COOKIE), "oauth") != state:
        raise BadRequest("로그인 요청이 맞지 않아요 — 다시 시도해 주세요")
    try:
        account = google.account(code, _redirect_uri(request))
    except GoogleLoginError:
        return _back_to_app("failed")
    user = me_service.upsert_google_user(db, account.sub, account.email)
    res = _back_to_app()
    set_login_cookie(res, user.user_id)
    return res


@router.post("/logout", summary="로그아웃", status_code=204)
def logout(response: Response) -> None:
    clear_login_cookie(response)
