"""트레이 표(tray_items). 일정 하나에 담긴 장소들."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TrayItemRow(Base):
    # API 모양 TrayItem 과 이름이 겹치지 않게 Row 를 붙였다
    __tablename__ = "tray_items"
    __table_args__ = (
        CheckConstraint("position BETWEEN 1 AND 10", name="ck_tray_items_position"),
        CheckConstraint("dwell_min >= 1", name="ck_tray_items_dwell_min"),
        CheckConstraint(
            "mode_to_next IN ('walk', 'car', 'transit')", name="ck_tray_items_mode_to_next"
        ),
        # 같은 순서 번호가 두 개 생기지 않게. 순서 바꾸기 중에는 잠깐 겹치므로 commit 할 때 검사한다
        UniqueConstraint(
            "plan_id",
            "position",
            name="uq_tray_items_plan_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plans.plan_id", ondelete="CASCADE"), primary_key=True
    )
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger)
    dwell_min: Mapped[int | None] = mapped_column(SmallInteger)
    mode_to_next: Mapped[str | None] = mapped_column(Text)
