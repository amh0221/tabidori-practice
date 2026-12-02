"""계정 표(users). Google 로그인으로 만들어진다. DB 설계 그대로."""

import datetime as dt  # 날짜 · 시각 타입
import uuid  # UUID 타입

from sqlalchemy import CheckConstraint, DateTime, Text, Uuid, text  # 칸 타입 · 제약
from sqlalchemy.orm import Mapped, mapped_column  # 칸 하나를 정의하는 도구

from app.core.db import Base  # 모든 표의 부모


class User(Base):  # 계정 하나
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),  # 역할은 2개 값만
    )

    user_id: Mapped[uuid.UUID] = mapped_column(  # 사용자 번호 (*필수)
        Uuid, primary_key=True, server_default=text("uuidv7()")
    )
    google_sub: Mapped[str] = mapped_column(Text, unique=True)  # Google 계정 식별자, 겹치면 안 됨 (*필수)
    email: Mapped[str] = mapped_column(Text)  # 이메일 (*필수)
    role: Mapped[str] = mapped_column(Text, server_default=text("'user'"))  # 역할 (기본값 user)
    created_at: Mapped[dt.datetime] = mapped_column(  # 가입일 (기본값 지금)
        DateTime(timezone=True), server_default=text("now()")
    )
    

    