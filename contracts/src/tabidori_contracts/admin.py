"""관리자 화면 요청 및 응답 — 큐레이션 스팟 · 태그 · 여행 지역 · 장소 이름표 · 장소 집계."""

import datetime as dt
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from tabidori_contracts.spots import (
    AdmissionTicket,
    CategoryCode,
    OpeningHours,
    Photo,
    TagGroup,
)


class AdminSpotListItem(BaseModel):
    """관리 목록 한 줄."""

    spot_id: UUID
    place_id: str
    name_ko: str
    category: CategoryCode
    area_id: int
    hours_checked_at: dt.date | None = None
    hours_stale: bool = Field(description="영업시간을 확인한 지 1년이 지났거나 확인한 적 없음")


class SpotWriteRequest(BaseModel):
    """스팟 등록 · 수정. 기본 정보 · 태그 · 계절별 영업시간 · 입장권을 한 번에 통째로 보낸다.
    비 올 때 실내 판정은 「실내」 태그로 한다(박물관 · 실내 시설에는 꼭 붙인다)."""

    place_id: str = Field(min_length=1, description="Google 장소 ID. 장소 검색으로 고른다")
    name_ko: str = Field(min_length=1)
    name_ja: str = Field(min_length=1, description="현지 간판과 맞춰 보기용")
    category: CategoryCode
    area_id: int
    tag_ids: list[int] = Field(default_factory=list)
    description: str | None = Field(default=None, description="한 줄 소개")
    photo: Photo | None = Field(default=None, description="직접 촬영 또는 Wikimedia Commons 만")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    dwell_min: int | None = Field(default=None, ge=1, description="기본 체류시간(분)")
    official_url: str | None = None
    notice_url: str | None = None
    parking: Literal["yes", "no", "unknown"] = "unknown"
    reservation_required: bool = False
    fee_status: Literal["unknown", "free", "paid"] = "unknown"
    admission_note: str | None = None
    hours: list[OpeningHours] = Field(
        default_factory=list, description="어느 줄에도 없는 요일은 정기휴무"
    )
    tickets: list[AdmissionTicket] = Field(default_factory=list)
    hours_checked_at: dt.date | None = Field(default=None, description="영업시간을 확인한 날")


class AdminSpot(SpotWriteRequest):
    """관리자 수정 화면의 스팟 전체."""

    spot_id: UUID
    updated_at: dt.datetime


class TagWriteRequest(BaseModel):
    name_ko: str = Field(min_length=1, description="필터 칩에 보이는 이름. 겹치면 409")
    tag_group: TagGroup
    sort_order: int = Field(default=0, description="작을수록 앞")


class AreaWriteRequest(BaseModel):
    name_ko: str = Field(min_length=1, description="화면에 보이는 이름(예: 교토). 겹치면 409")
    latitude: float = Field(ge=-90, le=90, description="착지 좌표(지역 중심)")
    longitude: float = Field(ge=-180, le=180)


class PlaceLabel(BaseModel):
    """큐레이션 밖 장소에 채팅에서 붙은 이름. 모두에게 보이므로 틀리면 관리자가 고친다."""

    place_id: str
    name_ko: str
    name_ja: str
    source: Literal["claude", "admin"] = Field(description="admin = 관리자가 고친 이름(덮지 않음)")
    updated_at: dt.datetime


class PlaceLabelUpdateRequest(BaseModel):
    name_ko: str = Field(min_length=1)
    name_ja: str | None = Field(default=None, min_length=1, description="비우면 그대로")


class SpotStat(BaseModel):
    """많이 담긴 장소 — 큐레이션 추가 후보 찾기."""

    place_id: str
    name: str
    is_curated: bool
    tray_count: int = Field(description="이 장소를 담은 일정 수")
