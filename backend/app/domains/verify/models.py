"""임시 보관(session_cache). 이동시간은 약관상 30분만 보관할 수 있어 검증 결과를 여기에 둔다."""

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import DateTime, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class SessionCache(Base):
    __tablename__ = "session_cache"

    # 일정 ID 지만 FK 를 걸지 않는다 — 일정이 지워져도 30분 뒤 저절로 만료된다
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
