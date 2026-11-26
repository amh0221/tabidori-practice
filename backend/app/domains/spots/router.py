from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented
from app.domains.spots import service
from tabidori_contracts.spots import Category

router = APIRouter(prefix="/api", tags=["스팟 찾기"])


@router.get("/spots", summary="[구현 전] 큐레이션 스팟 목록", responses=NOT_YET)
async def list_spots() -> None:
    """팀이 조사한 스팟. 지역 · 카테고리 · 태그로 거른다."""
    not_implemented()


@router.get("/spots/{place_id}", summary="[구현 전] 스팟 상세", responses=NOT_YET)
async def get_spot(place_id: str) -> None:
    """사진(작성자 · 라이선스 표기), 영업시간, 입장료, 주차장, 그날의 임시휴무 배지."""
    not_implemented()


@router.get("/tags", summary="[구현 전] 태그 목록", responses=NOT_YET)
async def list_tags() -> None:
    """필터 칩에 쓴다."""
    not_implemented()


@router.get("/categories", summary="카테고리 목록", response_model=list[Category])
async def list_categories() -> list[Category]:
    """관광지 · 액티비티 · 쇼핑 · 맛집 · 카페 · 기타."""
    return service.list_categories()


@router.get("/places/search", summary="[구현 전] 큐레이션 밖 장소 검색", responses=NOT_YET)
async def search_places() -> None:
    """[+ 스팟 추가]. Google Places 를 서버가 대신 부른다.
    결과의 Google 이름은 저장하지 않는다(약관)."""
    not_implemented()
