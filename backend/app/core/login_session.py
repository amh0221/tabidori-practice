"""로그인 쿠키(tabidori_session). Google 로그인이 끝나면 사용자 ID 에 도장을 찍어 내려준다."""

import uuid

from fastapi import Request, Response

from app.core.config import settings
from app.core.signing import sign, unsign

COOKIE = "tabidori_session"
_PURPOSE = "login"
_MAX_AGE = 60 * 60 * 24 * 14


def read_user_id(request: Request) -> uuid.UUID | None:
    value = unsign(request.cookies.get(COOKIE), _PURPOSE)
    if value is None:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


def set_login_cookie(response: Response, user_id: uuid.UUID) -> None:
    response.set_cookie(
        COOKIE,
        sign(str(user_id), _PURPOSE),
        max_age=_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def clear_login_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")
