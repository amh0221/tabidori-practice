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
    Index,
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
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_areas_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_areas_longitude"),
    )

    area_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name_ko: Mapped[str] = mapped_column(Text, unique=True)
    # 착지 화면 지도의 중심 · 장소 검색 위치 편향의 중심
    latitude: Mapped[float] = mapped_column(Double)
    longitude: Mapped[float] = mapped_column(Double)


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
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_curated_spots_latlng"),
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
    # 공식 사이트가 없거나 닫힌 스팟도 있어서 선택. 임시휴무 확인은 다음 출처로 넘어간다
    official_url: Mapped[str | None] = mapped_column(Text)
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
    __table_args__ = (Index("curated_spot_tags_tag_idx", "tag_id"),)

    spot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curated_spots.spot_id", ondelete="CASCADE"), primary_key=True
    )
    # 쓰이는 태그는 못 지운다 — 지우면 스팟에서 조용히 빠지지 않게
    tag_id: Mapped[int] = mapped_column(ForeignKey("tags.tag_id"), primary_key=True)


# 기간 날짜 MM-DD (01-01 ~ 12-31)
_MD = r"'^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$'"


class CuratedHours(Base):
    __tablename__ = "curated_hours"
    __table_args__ = (
        CheckConstraint("cardinality(dows) >= 1", name="ck_curated_hours_dows"),
        CheckConstraint(
            "dows <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::smallint[]", name="ck_curated_hours_dows_range"
        ),
        CheckConstraint(
            "start_md ~ " + _MD,
            name="ck_curated_hours_start_md",
        ),
        CheckConstraint("end_md ~ " + _MD, name="ck_curated_hours_end_md"),
        Index("curated_hours_spot_idx", "spot_id"),
    )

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
    # 0 = 무료, NULL = 모름. 음수는 없다
    __table_args__ = (
        CheckConstraint("price_adult >= 0", name="ck_admission_tickets_price_adult"),
        CheckConstraint("price_teen >= 0", name="ck_admission_tickets_price_teen"),
        CheckConstraint("price_senior >= 0", name="ck_admission_tickets_price_senior"),
        CheckConstraint("price_child >= 0", name="ck_admission_tickets_price_child"),
        Index("admission_tickets_spot_idx", "spot_id"),
    )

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
