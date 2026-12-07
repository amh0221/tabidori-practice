"""스팟 찾기 요청 및 응답"""

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from tabidori_contracts.closure import ClosureCheck

CategoryCode = Literal["sight", "activity", "shopping", "restaurant", "cafe", "etc"]


class Category(BaseModel):
    code: CategoryCode = Field(description="코드에서 쓰는 값. DB와 같다")
    name_ko: str = Field(description="화면에 보이는 이름")


TagGroup = Literal["scenery", "season", "facility", "audience"]
"""태그 묶음. scenery 분위기 · 경치 · season 계절 · 이벤트 ·
facility 설비 · audience 대상 · 장면."""


class Tag(BaseModel):
    tag_id: int
    tag_group: TagGroup
    name_ko: str = Field(description="필터 칩에 보이는 이름")
    sort_order: int = Field(default=0, description="작을수록 앞")


class Photo(BaseModel):
    """직접 촬영 또는 Wikimedia Commons 만. 화면은 사진 아래에 작성자 · 라이선스를 꼭 표시한다."""

    url: str
    author: str | None = None
    license: str | None = None
    source_url: str | None = Field(default=None, description="사진 출처 페이지")


class SpotSummary(BaseModel):
    """큐레이션 목록 카드."""

    spot_id: UUID
    place_id: str = Field(description="Google 장소 ID. 트레이에 담을 때 이 값을 보낸다")
    name_ko: str
    name_ja: str = Field(description="현지 간판과 맞춰 보기용")
    category: CategoryCode
    area_id: int
    tags: list[Tag] = Field(default_factory=list)
    description: str | None = Field(default=None, description="한 줄 소개")
    photo: Photo | None = None
    latitude: float | None = None
    longitude: float | None = None
    dwell_min: int | None = Field(default=None, description="기본 체류시간(분)")


class OpeningHours(BaseModel):
    """영업시간 한 줄. 기간(월-일) × 요일 묶음마다 하나. 어느 줄에도 없는 요일은 정기휴무."""

    start_md: str = Field(pattern=r"^\d{2}-\d{2}$", description="기간 시작 MM-DD")
    end_md: str = Field(
        pattern=r"^\d{2}-\d{2}$", description="기간 끝 MM-DD. 시작보다 앞이면 해를 넘김"
    )
    dows: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        min_length=1, description="요일 묶음. 0 = 월요일 … 6 = 일요일"
    )
    open_time: dt.time
    close_time: dt.time


class AdmissionTicket(BaseModel):
    label: str = Field(description="티켓 이름(예: 본당 · 정원 공통권)")
    price_adult: int | None = Field(default=None, ge=0, description="엔")
    price_teen: int | None = Field(default=None, ge=0)
    price_senior: int | None = Field(default=None, ge=0)
    price_child: int | None = Field(default=None, ge=0)
    ticket_note: str | None = Field(default=None, description="이용 제한 메모")


class SpotDetail(SpotSummary):
    official_url: str | None = Field(default=None, description="공식 사이트. 없으면 null")
    notice_url: str | None = None
    parking: Literal["yes", "no", "unknown"]
    reservation_required: bool
    fee_status: Literal["unknown", "free", "paid"]
    admission_note: str | None = Field(default=None, description="나이 기준 메모")
    hours: list[OpeningHours] = Field(default_factory=list)
    tickets: list[AdmissionTicket] = Field(default_factory=list)
    hours_checked_at: dt.date | None = Field(default=None, description="영업시간을 확인한 날")
    closure: ClosureCheck | None = Field(
        default=None, description="date 를 주면 그날의 임시휴무 배지"
    )


class PlaceSearchResult(BaseModel):
    """Google 장소 검색 결과. 이름은 약관상 저장하지 않는다 — 저장하는 것은 place_id 하나."""

    place_id: str
    name: str
    address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    is_curated: bool = Field(description="이미 큐레이션 스팟인가")
