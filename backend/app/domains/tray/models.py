"""트레이 표(tray_items). 일정 하나에 담긴 장소들. 칸 이름 · 제약은 DB 설계 그대로."""

import uuid  # UUID 타입

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, Text  # 칸 타입 · 제약
from sqlalchemy.orm import Mapped, mapped_column  # 칸 하나를 정의하는 도구

from app.core.db import Base  # 모든 표의 부모


class TrayItemRow(Base):  # API 모양 TrayItem 과 이름이 겹치지 않게 Row 를 붙임
    __tablename__ = "tray_items"  # DB 의 표 이름
    __table_args__ = (  # 표 전체 규칙
        CheckConstraint("position BETWEEN 1 AND 10", name="ck_tray_items_position"),  # 순서는 1~10
        CheckConstraint("dwell_min >= 1", name="ck_tray_items_dwell_min"),  # 체류시간은 1분 이상
        CheckConstraint(  # 다음 이동수단은 3개 값만
            "mode_to_next IN ('walk', 'car', 'transit')", name="ck_tray_items_mode_to_next"
        ),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(  # 어느 일정의 트레이인지 (*필수)
        ForeignKey("plans.plan_id", ondelete="CASCADE"), primary_key=True  # 일정을 지우면 같이 지움
    )
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)  # Google 장소 ID (*필수)
    position: Mapped[int] = mapped_column(SmallInteger)  # 순서 1~10 (*필수)
    dwell_min: Mapped[int | None] = mapped_column(SmallInteger)  # 체류시간(분). 비면 기본 규칙
    mode_to_next: Mapped[str | None] = mapped_column(Text)  # 다음 스팟까지 이동수단. 비면 기본 규칙