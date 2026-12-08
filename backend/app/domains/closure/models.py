"""임시휴무 확인 장부(loop_a_results). 장소 × 날짜 하나에 한 줄."""

import datetime as dt

from sqlalchemy import CheckConstraint, Date, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class LoopAResult(Base):
    __tablename__ = "loop_a_results"
    __table_args__ = (
        CheckConstraint(
            "status IN ('checking', 'done', 'failed')", name="ck_loop_a_results_status"
        ),
        CheckConstraint(
            "badge IN ('red', 'orange', 'blue', 'green', 'yellow', 'white')",
            name="ck_loop_a_results_badge",
        ),
    )

    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    status: Mapped[str] = mapped_column(Text)
    run_id: Mapped[str | None] = mapped_column(Text)
    thread_id: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str | None] = mapped_column(Text)
    path: Mapped[str | None] = mapped_column(Text)
    badge: Mapped[str | None] = mapped_column(Text)
    quote: Mapped[str | None] = mapped_column(Text)
    rejected_quote: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
