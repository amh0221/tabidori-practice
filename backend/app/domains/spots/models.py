"""스팟 쪽 표: 여행 지역 · 카테고리 · 큐레이션 스팟 · 큐레이션 밖 장소 이름. DB 설계 그대로."""

import datetime as dt  # 날짜 · 시각 타입 (dataclasses 아님!)
import uuid  # UUID 타입

from sqlalchemy import (  # 칸 타입 · 제약
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    SmallInteger,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column  # 칸 하나를 정의하는 도구

from app.core.db import Base  # 모든 표의 부모


class Area(Base):  # 여행 지역 (교토 · 오사카 …)
    __tablename__ = "areas"

    area_id: Mapped[int] = mapped_column(Integer, primary_key=True)  # 지역 번호 (*필수)
    name_ko: Mapped[str] = mapped_column(Text, unique=True)  # 지역 이름, 겹치면 안 됨 (*필수)


class Category(Base):  # 카테고리 6개 (sight · activity · shopping · restaurant · cafe · etc)
    __tablename__ = "categories"

    code: Mapped[str] = mapped_column(Text, primary_key=True)  # 카테고리 코드 (*필수)
    name_ko: Mapped[str] = mapped_column(Text)  # 화면에 보이는 이름 (*필수)
    

class CuratedSpot(Base):  # 큐레이션 스팟 (관리자가 등록한 추천 장소)
    __tablename__ = "curated_spots"
    __table_args__ = (  # 표 전체 규칙
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_curated_spots_latitude"),  # 위도 범위
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_curated_spots_longitude"),  # 경도 범위
        CheckConstraint("dwell_min >= 1", name="ck_curated_spots_dwell_min"),  # 체류시간 1분 이상
        CheckConstraint(  # 주차장은 3개 값만
            "parking IN ('yes', 'no', 'unknown')", name="ck_curated_spots_parking"
        ),
        CheckConstraint(  # 입장료 상태는 3개 값만
            "fee_status IN ('unknown', 'free', 'paid')", name="ck_curated_spots_fee_status"
        ),
    )

    # ── 기본 정보 ──
    spot_id: Mapped[uuid.UUID] = mapped_column(  # 스팟 번호 (*필수)
        Uuid, primary_key=True, server_default=text("uuidv7()")
    )
    place_id: Mapped[str] = mapped_column(Text, unique=True)  # Google 장소 ID, 겹치면 안 됨 (*필수)
    name_ja: Mapped[str] = mapped_column(Text)  # 일본어 이름 (*필수)
    name_ko: Mapped[str] = mapped_column(Text)  # 한국어 이름 (*필수) — 트레이 이름으로 씀
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))  # 카테고리 (*필수)
    area_id: Mapped[int] = mapped_column(ForeignKey("areas.area_id"))  # 여행 지역 (*필수)
    official_url: Mapped[str] = mapped_column(Text)  # 공식 사이트 주소 (*필수)
    notice_url: Mapped[str | None] = mapped_column(Text)  # 공지 페이지 주소
    latitude: Mapped[float | None] = mapped_column(Double)  # 위도
    longitude: Mapped[float | None] = mapped_column(Double)  # 경도
    description: Mapped[str | None] = mapped_column(Text)  # 한 줄 소개
    dwell_min: Mapped[int | None] = mapped_column(SmallInteger)  # 기본 체류시간(분)

    # ── 방문 정보 ──
    parking: Mapped[str] = mapped_column(Text, server_default=text("'unknown'"))  # 주차장 (기본값 unknown)
    reservation_required: Mapped[bool] = mapped_column(  # 예약 필수 (기본값 false)
        Boolean, server_default=text("false")
    )
    fee_status: Mapped[str] = mapped_column(Text, server_default=text("'unknown'"))  # 입장료 상태 (기본값 unknown)
    admission_note: Mapped[str | None] = mapped_column(Text)  # 나이 기준 메모

    # ── 사진 (Wikimedia Commons · 직접 촬영만. 작성자 · 라이선스 표시 필수) ──
    photo_url: Mapped[str | None] = mapped_column(Text)  # 사진 주소
    photo_author: Mapped[str | None] = mapped_column(Text)  # 사진 작성자
    photo_license: Mapped[str | None] = mapped_column(Text)  # 사진 라이선스
    photo_source_url: Mapped[str | None] = mapped_column(Text)  # 사진 출처 페이지

    # ── 관리 ──
    hours_checked_at: Mapped[dt.date | None] = mapped_column(Date)  # 영업시간 확인일
    created_at: Mapped[dt.datetime] = mapped_column(  # 등록일 (기본값 지금)
        DateTime(timezone=True), server_default=text("now()")
    )
    updated_at: Mapped[dt.datetime] = mapped_column(  # 수정일 (기본값 지금)
        DateTime(timezone=True), server_default=text("now()")
    )    
    

class PlaceLabel(Base):  # 큐레이션 밖 장소 이름표 (채팅에서 붙은 한국어 이름)
    __tablename__ = "place_labels"
    __table_args__ = (
        CheckConstraint(  # 출처는 2개 값만
            "source IN ('claude', 'admin')", name="ck_place_labels_source"
        ),
    )

    place_id: Mapped[str] = mapped_column(Text, primary_key=True)  # Google 장소 ID (*필수)
    name_ko: Mapped[str] = mapped_column(Text)  # 한국어 이름 (*필수) — 트레이 이름으로 씀
    name_ja: Mapped[str] = mapped_column(Text)  # 일본어 이름 (*필수)
    source: Mapped[str] = mapped_column(  # 누가 붙인 이름인지 (기본값 claude)
        Text, server_default=text("'claude'")  # claude = 채팅이 붙임 · admin = 관리자가 고침
    )
    created_at: Mapped[dt.datetime] = mapped_column(  # 등록 시각 (기본값 지금)
        DateTime(timezone=True), server_default=text("now()")
    )
    updated_at: Mapped[dt.datetime] = mapped_column(  # 수정 시각 (기본값 지금)
        DateTime(timezone=True), server_default=text("now()")
    )    