import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.core.db import DbSession
from app.core.rate_limit import RateLimit
from app.core.stub import err
from app.domains.spots import service
from app.domains.spots.clients import PlacesClient, get_places_client, get_places_limit
from tabidori_contracts.spots import (
    Category,
    CategoryCode,
    PlaceSearchResult,
    SpotDetail,
    SpotSummary,
    Tag,
)

router = APIRouter(prefix="/api", tags=["스팟 찾기"])

Places = Annotated[PlacesClient, Depends(get_places_client)]
PlacesLimit = Annotated[RateLimit, Depends(get_places_limit)]


@router.get("/spots", summary="큐레이션 스팟 목록", response_model=list[SpotSummary])
def list_spots(
    db: DbSession,
    area_id: int | None = None,
    category: CategoryCode | None = None,
    tag_id: Annotated[list[int], Query(description="여러 개면 모두 가진 스팟만")] = [],  # noqa: B006
) -> list[SpotSummary]:
    """팀이 조사한 스팟. 지역 · 카테고리 · 태그로 거른다."""
    return service.list_spots(db, area_id, category, tag_id)


@router.get(
    "/spots/{place_id}",
    summary="스팟 상세",
    response_model=SpotDetail,
    responses={404: err("큐레이션 스팟이 아님")},
)
def get_spot(
    place_id: str,
    db: DbSession,
    date: Annotated[dt.date | None, Query(description="주면 그날의 임시휴무 배지")] = None,
) -> SpotDetail:
    """사진(작성자 · 라이선스 표기), 영업시간, 입장료, 주차장, 그날의 임시휴무 배지.
    임시휴무 배지(closure)는 임시휴무 확인(#45) 전까지 항상 null."""
    return service.get_spot_detail(db, place_id, date)


@router.get("/tags", summary="태그 목록", response_model=list[Tag])
def list_tags(db: DbSession) -> list[Tag]:
    """필터 칩에 쓴다."""
    return service.list_tags(db)


@router.get("/categories", summary="카테고리 목록", response_model=list[Category])
async def list_categories() -> list[Category]:
    """관광지 · 액티비티 · 쇼핑 · 맛집 · 카페 · 기타."""
    return service.list_categories()


@router.get(
    "/places/search",
    summary="큐레이션 밖 장소 검색",
    response_model=list[PlaceSearchResult],
    responses={
        429: err("검색이 너무 잦음(한 사람 1분 · 서버 하루 상한)"),
        503: err("장소 검색 키가 없거나 Google 이 응답하지 않음"),
    },
)
def search_places(
    request: Request,
    db: DbSession,
    places: Places,
    limit: PlacesLimit,
    q: Annotated[str, Query(min_length=1)],
    area_id: Annotated[int | None, Query(description="주면 그 지역 근처 결과를 먼저")] = None,
) -> list[PlaceSearchResult]:
    """[+ 스팟 추가]. Google Places 를 서버가 대신 부른다.
    결과의 Google 이름은 저장하지 않는다(약관). 부를 때마다 요금이 나가서 호출 상한이 있다."""
    who = request.client.host if request.client else "unknown"
    return service.search_places(db, places, limit, who, q, area_id)
