"""익명 주인 쿠키(tabidori_anon). 로그인 전에는 이 쿠키로 「이 일정의 주인」을 확인한다.

로그인은 확정할 때만 하므로, 착지부터 검증까지는 이 쿠키가 주인 증명이다.
"""

import uuid

from fastapi import Request, Response

from app.core.config import settings
from app.core.signing import sign, unsign

COOKIE = "tabidori_anon"
_PURPOSE = "anon"
_MAX_AGE = 60 * 60 * 24 * 30  # 초안은 30일 무활동이면 지우므로 쿠키도 그만큼


def read_anon_id(request: Request) -> uuid.UUID | None:
    value = unsign(request.cookies.get(COOKIE), _PURPOSE)
    if value is None:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


def issue_anon_cookie(request: Request, response: Response) -> uuid.UUID:
    """쿠키가 있으면 그 값을, 없으면(또는 도장이 틀리면) 새로 만들어 내려준다."""
    anon_id = read_anon_id(request)
    if anon_id is None:
        anon_id = uuid.uuid4()
        response.set_cookie(
            COOKIE,
            sign(str(anon_id), _PURPOSE),
            max_age=_MAX_AGE,
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )
    return anon_id


def clear_anon_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")
