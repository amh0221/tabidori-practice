"""일정 표(plans). 칸 이름 · 제약은 DB 설계(ERDCloud) 그대로."""

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    Time,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint(
            "owner_id IS NOT NULL OR anon_session_id IS NOT NULL", name="ck_plans_has_owner"
        ),
        CheckConstraint(
            "status IN ('editing', 'verifying', 'result', 'confirmed')", name="ck_plans_status"
        ),
        CheckConstraint(
            "cardinality(allowed_modes) >= 1 AND allowed_modes <@ ARRAY['walk', 'car', 'transit']",
            name="ck_plans_allowed_modes",
        ),
        CheckConstraint("loop_a_count BETWEEN 0 AND 30", name="ck_plans_loop_a_count"),
        CheckConstraint(
            "(status = 'confirmed') = (confirmed_at IS NOT NULL)", name="ck_plans_confirmed_pair"
        ),
        CheckConstraint("replaces_plan_id <> plan_id", name="ck_plans_replaces_not_self"),
        # 검증 결과는 통째로 저장한다 — 4칸이 같이 비거나 같이 찬다
        CheckConstraint(
            "(verified_at IS NULL) = (verified_tray_version IS NULL)"
            " AND (verified_at IS NULL) = (has_bottleneck IS NULL)"
            " AND (verified_at IS NULL) = (violations IS NULL)",
            name="ck_plans_verify_together",
        ),
        CheckConstraint(
            "status NOT IN ('result', 'confirmed') OR verified_at IS NOT NULL",
            name="ck_plans_result_needs_verify",
        ),
        CheckConstraint(
            "violations IS NULL OR jsonb_typeof(violations) = 'array'",
            name="ck_plans_violations_array",
        ),
        # 30일 안 쓴 비로그인 일정 정리용
        Index(
            "plans_anon_cleanup_idx", "last_active_at", postgresql_where=text("owner_id IS NULL")
        ),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("uuidv7()")
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), index=True
    )
    anon_session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    date: Mapped[dt.date | None] = mapped_column(Date)
    start_time: Mapped[dt.time] = mapped_column(Time, server_default=text("'09:00'"))
    end_time: Mapped[dt.time | None] = mapped_column(Time)
    allowed_modes: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{walk,transit}'")
    )
    # API 에서는 area_id 로 내보낸다
    filter_area_id: Mapped[int | None] = mapped_column(
        ForeignKey("areas.area_id", ondelete="SET NULL")
    )
    # API 에서는 stage 로 내보낸다
    status: Mapped[str] = mapped_column(Text, server_default=text("'editing'"))
    tray_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    undo_snapshot: Mapped[Any | None] = mapped_column(JSONB)
    undo_turn: Mapped[int | None] = mapped_column(Integer)
    pending_confirm_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    loop_a_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    replaces_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("plans.plan_id", ondelete="SET NULL"), unique=True
    )
    confirmed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    verified_tray_version: Mapped[int | None] = mapped_column(Integer)
    verified_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    has_bottleneck: Mapped[bool | None] = mapped_column(Boolean)
    # none_as_null: 파이썬 None 을 JSON null 이 아니라 SQL NULL 로 저장 (검증 칸 짝 제약 때문)
    violations: Mapped[Any | None] = mapped_column(JSONB(none_as_null=True))
    last_active_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
