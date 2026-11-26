"""계정 응답."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class User(BaseModel):
    user_id: UUID
    email: str
    role: Literal["user", "admin"] = Field(description="admin 이면 관리자 화면에 들어갈 수 있다")


class MeResponse(BaseModel):
    """로그인하지 않아도 200. 익명이면 user 가 비어 있다.
    화면이 「로그인 버튼」을 그릴지 정하는 데 쓴다."""

    logged_in: bool
    user: User | None = None
