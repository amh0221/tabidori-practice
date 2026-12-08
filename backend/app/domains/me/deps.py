"""로그인한 사람을 꺼내는 의존성. 라우터가 Depends 로 건다."""

from typing import Annotated

from fastapi import Depends, Request

from app.core.db import DbSession
from app.core.errors import Forbidden, Unauthorized
from app.core.login_session import read_user_id
from app.domains.me import service
from app.domains.me.models import User


def current_user(request: Request, db: DbSession) -> User | None:
    return service.get_user(db, read_user_id(request))


CurrentUser = Annotated[User | None, Depends(current_user)]


def require_user(user: CurrentUser) -> User:
    if user is None:
        raise Unauthorized("로그인이 필요해요")
    return user


LoggedInUser = Annotated[User, Depends(require_user)]


def require_admin(user: LoggedInUser) -> User:
    if user.role != "admin":
        raise Forbidden("관리자만 쓸 수 있어요")
    return user
