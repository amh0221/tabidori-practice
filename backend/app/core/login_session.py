"""로그인 쿠키(tabidori_session). 쿠키를 심는 쪽은 Google 로그인(#46)에서 만든다.

여기서는 읽기만 한다 — 로그인한 뒤에도 내 일정을 찾을 수 있게 주인 확인에서 쓴다.
"""

import uuid

from fastapi import Request

from app.core.signing import unsign

COOKIE = "tabidori_session"
_PURPOSE = "login"


def read_user_id(request: Request) -> uuid.UUID | None:
    value = unsign(request.cookies.get(COOKIE), _PURPOSE)
    if value is None:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None
