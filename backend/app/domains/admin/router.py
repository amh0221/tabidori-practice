import datetime as dt
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.clock import get_today
from app.core.db import DbSession
from app.core.rate_limit import RateLimit
from app.core.stub import NOT_YET, err, not_implemented
from app.domains.admin import service
from app.domains.areas import service as areas_service
from app.domains.me.deps import require_admin
from app.domains.me.models import User
from app.domains.spots import service as spots_service
from app.domains.spots.clients import PlacesClient, get_places_client, get_places_limit
from tabidori_contracts.admin import (
    AdminSpot,
    AdminSpotListItem,
    AreaWriteRequest,
    PlaceLabel,
    PlaceLabelUpdateRequest,
    SpotStat,
    SpotWriteRequest,
    TagWriteRequest,
)
from tabidori_contracts.areas import Area
from tabidori_contracts.spots import PlaceSearchResult, Tag

# 관리자(role = admin)만 — 로그인 안 했으면 401, 관리자가 아니면 403
router = APIRouter(
    prefix="/api/admin",
    tags=["관리자"],
    dependencies=[Depends(require_admin)],
    responses={401: err("로그인 필요"), 403: err("관리자가 아님")},
)
Admin = Annotated[User, Depends(require_admin)]
Today = Annotated[dt.date, Depends(get_today)]
NO_SPOT = err("없는 스팟")


# ── 큐레이션 스팟 등록 ──
@router.get(
    "/places/search",
    summary="등록할 장소 검색",
    response_model=list[PlaceSearchResult],
    responses={429: err("너무 잦음"), 503: err("Google 키가 없거나 실패")},
)
def search_places(
    admin: Admin,
    db: DbSession,
    places: Annotated[PlacesClient, Depends(get_places_client)],
    limit: Annotated[RateLimit, Depends(get_places_limit)],
    q: Annotated[str, Query(min_length=1, description="검색어")],
    area_id: Annotated[int | None, Query(description="주면 그 지역 근처를 먼저")] = None,
) -> list[PlaceSearchResult]:
    """이름으로 찾아 place_id 를 고른다. 이미 큐레이션 스팟이면 is_curated 로 알린다.
    검색 결과의 Google 이름은 저장하지 않는다 — 저장하는 것은 place_id 하나."""
    who = f"admin:{admin.user_id}"
    return spots_service.search_places(db, places, limit, who, q, area_id)


@router.post("/spots/autofill", summary="[구현 전] Wikipedia 에서 가져오기", responses=NOT_YET)
async def autofill_spot() -> None:
    """사진 · 작성자 · 라이선스 · 좌표 · 일본어 이름을 채운다(Claude 호출).
    사람이 Wikimedia 파일 페이지와 대조해 확인한다."""
    not_implemented()


@router.get("/spots", summary="큐레이션 스팟 목록", response_model=list[AdminSpotListItem])
def list_spots(db: DbSession, today: Today) -> list[AdminSpotListItem]:
    """지역 · 이름 순. 영업시간을 확인한 지 1년이 지났거나 확인한 적 없으면 hours_stale."""
    return service.list_spots(db, today)


@router.get(
    "/spots/{spot_id}",
    summary="스팟 하나 불러오기",
    response_model=AdminSpot,
    responses={404: NO_SPOT},
)
def get_spot(spot_id: UUID, db: DbSession) -> AdminSpot:
    """수정 화면에 불러온다(태그 · 영업시간 · 입장권 포함)."""
    return service.get_spot(db, spot_id)


@router.post(
    "/spots",
    summary="스팟 등록",
    response_model=AdminSpot,
    status_code=201,
    responses={400: err("없는 지역 · 태그, 좌표 반쪽"), 409: err("이미 등록된 place_id")},
)
def create_spot(body: SpotWriteRequest, db: DbSession) -> AdminSpot:
    """기본 정보 · 태그 · 계절별 영업시간 · 입장권을 한 트랜잭션으로 저장한다."""
    return service.create_spot(db, body)


@router.put(
    "/spots/{spot_id}",
    summary="스팟 수정",
    response_model=AdminSpot,
    responses={400: err("없는 지역 · 태그, 좌표 반쪽"), 404: NO_SPOT, 409: err("겹치는 place_id")},
)
def update_spot(spot_id: UUID, body: SpotWriteRequest, db: DbSession) -> AdminSpot:
    """등록과 같은 모양을 통째로 보낸다. 태그 · 영업시간 · 입장권은 보낸 것으로 바뀐다."""
    return service.update_spot(db, spot_id, body)


@router.delete("/spots/{spot_id}", summary="스팟 삭제", status_code=204, responses={404: NO_SPOT})
def delete_spot(spot_id: UUID, db: DbSession) -> None:
    """트레이에 담긴 같은 장소는 남는다(큐레이션 밖 장소가 될 뿐)."""
    service.delete_spot(db, spot_id)


# ── 기준 목록 ──
@router.get("/tags", summary="태그 목록", response_model=list[Tag])
def list_tags(db: DbSession) -> list[Tag]:
    return spots_service.list_tags(db)


@router.post(
    "/tags",
    summary="태그 추가",
    response_model=Tag,
    status_code=201,
    responses={409: err("같은 이름의 태그")},
)
def create_tag(body: TagWriteRequest, db: DbSession) -> Tag:
    return service.create_tag(db, body)


@router.patch(
    "/tags/{tag_id}",
    summary="태그 수정",
    response_model=Tag,
    responses={404: err("없는 태그"), 409: err("같은 이름의 태그")},
)
def update_tag(tag_id: int, body: TagWriteRequest, db: DbSession) -> Tag:
    return service.update_tag(db, tag_id, body)


@router.delete(
    "/tags/{tag_id}",
    summary="태그 삭제",
    status_code=204,
    responses={404: err("없는 태그"), 409: err("스팟에 붙어 있는 태그")},
)
def delete_tag(tag_id: int, db: DbSession) -> None:
    """스팟에 붙어 있으면 409 — 스팟에서 조용히 빠지지 않게 먼저 떼게 한다."""
    service.delete_tag(db, tag_id)


@router.get("/categories", summary="[구현 전] 카테고리 목록", responses=NOT_YET)
async def list_categories() -> None:
    not_implemented()


@router.post("/categories", summary="[구현 전] 카테고리 추가", status_code=201, responses=NOT_YET)
async def create_category() -> None:
    not_implemented()


@router.patch("/categories/{code}", summary="[구현 전] 카테고리 수정", responses=NOT_YET)
async def update_category(code: str) -> None:
    not_implemented()


@router.delete(
    "/categories/{code}", summary="[구현 전] 카테고리 삭제", status_code=204, responses=NOT_YET
)
async def delete_category(code: str) -> None:
    not_implemented()


@router.get("/areas", summary="여행 지역 목록", response_model=list[Area])
def list_areas(db: DbSession) -> list[Area]:
    return areas_service.list_areas(db)


@router.post(
    "/areas",
    summary="여행 지역 추가",
    response_model=Area,
    status_code=201,
    responses={409: err("같은 이름의 지역")},
)
def create_area(body: AreaWriteRequest, db: DbSession) -> Area:
    """이름 · 착지 좌표(지역 중심)."""
    return service.create_area(db, body)


@router.patch(
    "/areas/{area_id}",
    summary="여행 지역 수정",
    response_model=Area,
    responses={404: err("없는 지역"), 409: err("같은 이름의 지역")},
)
def update_area(area_id: int, body: AreaWriteRequest, db: DbSession) -> Area:
    return service.update_area(db, area_id, body)


@router.delete(
    "/areas/{area_id}",
    summary="여행 지역 삭제",
    status_code=204,
    responses={404: err("없는 지역"), 409: err("그 지역에 스팟이 남아 있음")},
)
def delete_area(area_id: int, db: DbSession) -> None:
    service.delete_area(db, area_id)


# ── 운영 ──
@router.get("/place-labels", summary="큐레이션 밖 장소 이름 목록", response_model=list[PlaceLabel])
def list_place_labels(db: DbSession) -> list[PlaceLabel]:
    """채팅에서 붙은 이름이 모두에게 보이므로, 틀린 이름을 관리자가 고칠 수 있게 한다(최근 순)."""
    return service.list_place_labels(db)


@router.patch(
    "/place-labels/{place_id}",
    summary="장소 이름 고치기",
    response_model=PlaceLabel,
    responses={404: err("이름표가 없는 장소")},
)
def update_place_label(place_id: str, body: PlaceLabelUpdateRequest, db: DbSession) -> PlaceLabel:
    """고친 이름은 source=admin 이 되어 채팅이 다시 덮지 않는다."""
    return service.update_place_label(db, place_id, body)


@router.get("/usage", summary="[구현 전] API 사용량 · 비용", responses=NOT_YET)
async def usage() -> None:
    """오늘 비용과 무료 한도 대비."""
    not_implemented()


@router.get("/spot-stats", summary="장소 이용 집계", response_model=list[SpotStat])
def spot_stats(
    db: DbSession,
    today: Today,
    days: Annotated[int | None, Query(ge=1, description="최근 며칠에 만든 일정만")] = None,
    curated: Annotated[
        bool | None, Query(description="false 면 큐레이션 밖 장소만(추가 후보 찾기)")
    ] = None,
) -> list[SpotStat]:
    """많이 담긴 장소(담은 일정 수 순, 50개까지) — 큐레이션 추가 후보."""
    return service.spot_stats(db, today, days, curated)
