"""큐레이션 쪽 표: 지역 · 카테고리 · 태그 · 스팟 · 영업시간 · 입장권 · 큐레이션 밖 장소 이름."""

import datetime as dt
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Area(Base):
    __tablename__ = "areas"

    area_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name_ko: Mapped[str] = mapped_column(Text, unique=True)


class Category(Base):
    __tablename__ = "categories"

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name_ko: Mapped[str] = mapped_column(Text)


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        CheckConstraint(
            "tag_group IN ('scenery', 'season', 'facility', 'audience')", name="ck_tags_tag_group"
        ),
    )

    tag_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tag_group: Mapped[str] = mapped_column(Text)
    name_ko: Mapped[str] = mapped_column(Text, unique=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))


class CuratedSpot(Base):
    __tablename__ = "curated_spots"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_curated_spots_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_curated_spots_longitude"),
        CheckConstraint("dwell_min >= 1", name="ck_curated_spots_dwell_min"),
        CheckConstraint("parking IN ('yes', 'no', 'unknown')", name="ck_curated_spots_parking"),
        CheckConstraint(
            "fee_status IN ('unknown', 'free', 'paid')", name="ck_curated_spots_fee_status"
        ),
    )

    spot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("uuidv7()")
    )
    place_id: Mapped[str] = mapped_column(Text, unique=True)
    name_ja: Mapped[str] = mapped_column(Text)
    name_ko: Mapped[str] = mapped_column(Text)
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))
    area_id: Mapped[int] = mapped_column(ForeignKey("areas.area_id"))
    official_url: Mapped[str] = mapped_column(Text)
    notice_url: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float | None] = mapped_column(Double)
    longitude: Mapped[float | None] = mapped_column(Double)
    description: Mapped[str | None] = mapped_column(Text)
    dwell_min: Mapped[int | None] = mapped_column(SmallInteger)
    parking: Mapped[str] = mapped_column(Text, server_default=text("'unknown'"))
    reservation_required: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    fee_status: Mapped[str] = mapped_column(Text, server_default=text("'unknown'"))
    admission_note: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(Text)
    photo_author: Mapped[str | None] = mapped_column(Text)
    photo_license: Mapped[str | None] = mapped_column(Text)
    photo_source_url: Mapped[str | None] = mapped_column(Text)
    hours_checked_at: Mapped[dt.date | None] = mapped_column(Date)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class CuratedSpotTag(Base):
    __tablename__ = "curated_spot_tags"

    spot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curated_spots.spot_id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.tag_id", ondelete="CASCADE"), primary_key=True
    )


class CuratedHours(Base):
    __tablename__ = "curated_hours"
    __table_args__ = (CheckConstraint("cardinality(dows) >= 1", name="ck_curated_hours_dows"),)

    hours_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curated_spots.spot_id", ondelete="CASCADE")
    )
    start_md: Mapped[str] = mapped_column(String(5))
    end_md: Mapped[str] = mapped_column(String(5))
    # 0 = 월요일 … 6 = 일요일. 묶음에 없는 요일 = 정기휴무
    dows: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    open_time: Mapped[dt.time] = mapped_column(Time)
    close_time: Mapped[dt.time] = mapped_column(Time)


class AdmissionTicket(Base):
    __tablename__ = "admission_tickets"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("uuidv7()")
    )
    spot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curated_spots.spot_id", ondelete="CASCADE")
    )
    label: Mapped[str] = mapped_column(Text)
    price_adult: Mapped[int | None] = mapped_column(Integer)
    price_teen: Mapped[int | None] = mapped_column(Integer)
    price_senior: Mapped[int | None] = mapped_column(Integer)
    price_child: Mapped[int | None] = mapped_column(Integer)
    ticket_note: Mapped[str | None] = mapped_column(Text)


class PlaceLabel(Base):
    __tablename__ = "place_labels"
    __table_args__ = (
        CheckConstraint("source IN ('claude', 'admin')", name="ck_place_labels_source"),
    )

    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    name_ko: Mapped[str] = mapped_column(Text)
    name_ja: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, server_default=text("'claude'"))
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
