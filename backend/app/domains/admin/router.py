from uuid import UUID

from fastapi import APIRouter

from app.core.stub import NOT_YET, not_implemented

# 관리자(role = admin)만 — 구현할 때 역할을 확인하는 의존성을 라우터 전체에 건다
router = APIRouter(prefix="/api/admin", tags=["관리자"])


# ── 큐레이션 스팟 등록 ──
@router.get("/places/search", summary="[구현 전] 등록할 장소 검색", responses=NOT_YET)
async def search_places() -> None:
    """이름으로 찾아 place_id 를 고른다.
    검색 결과의 Google 이름은 저장하지 않는다 — 저장하는 것은 place_id 하나."""
    not_implemented()


@router.post("/spots/autofill", summary="[구현 전] Wikipedia 에서 가져오기", responses=NOT_YET)
async def autofill_spot() -> None:
    """사진 · 작성자 · 라이선스 · 좌표 · 일본어 이름을 채운다(Claude 호출).
    사람이 Wikimedia 파일 페이지와 대조해 확인한다."""
    not_implemented()


@router.get("/spots", summary="[구현 전] 큐레이션 스팟 목록", responses=NOT_YET)
async def list_spots() -> None:
    """영업시간을 확인한 지 1년 지난 곳을 표시한다."""
    not_implemented()


@router.get("/spots/{spot_id}", summary="[구현 전] 스팟 하나 불러오기", responses=NOT_YET)
async def get_spot(spot_id: UUID) -> None:
    not_implemented()


@router.post("/spots", summary="[구현 전] 스팟 등록", status_code=201, responses=NOT_YET)
async def create_spot() -> None:
    """기본 정보 · 태그 · 계절별 영업시간 · 입장료를 한 트랜잭션으로 저장한다."""
    not_implemented()


@router.put("/spots/{spot_id}", summary="[구현 전] 스팟 수정", responses=NOT_YET)
async def update_spot(spot_id: UUID) -> None:
    not_implemented()


@router.delete(
    "/spots/{spot_id}", summary="[구현 전] 스팟 삭제", status_code=204, responses=NOT_YET
)
async def delete_spot(spot_id: UUID) -> None:
    not_implemented()


# ── 기준 목록 ──
@router.get("/tags", summary="[구현 전] 태그 목록", responses=NOT_YET)
async def list_tags() -> None:
    not_implemented()


@router.post("/tags", summary="[구현 전] 태그 추가", status_code=201, responses=NOT_YET)
async def create_tag() -> None:
    not_implemented()


@router.patch("/tags/{tag_id}", summary="[구현 전] 태그 수정", responses=NOT_YET)
async def update_tag(tag_id: int) -> None:
    not_implemented()


@router.delete("/tags/{tag_id}", summary="[구현 전] 태그 삭제", status_code=204, responses=NOT_YET)
async def delete_tag(tag_id: int) -> None:
    not_implemented()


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


@router.get("/areas", summary="[구현 전] 여행 지역 목록", responses=NOT_YET)
async def list_areas() -> None:
    not_implemented()


@router.post("/areas", summary="[구현 전] 여행 지역 추가", status_code=201, responses=NOT_YET)
async def create_area() -> None:
    not_implemented()


@router.patch("/areas/{area_id}", summary="[구현 전] 여행 지역 수정", responses=NOT_YET)
async def update_area(area_id: int) -> None:
    not_implemented()


@router.delete(
    "/areas/{area_id}", summary="[구현 전] 여행 지역 삭제", status_code=204, responses=NOT_YET
)
async def delete_area(area_id: int) -> None:
    not_implemented()


# ── 운영 ──
@router.get("/place-labels", summary="[구현 전] 큐레이션 밖 장소 이름 목록", responses=NOT_YET)
async def list_place_labels() -> None:
    """채팅에서 붙은 이름이 모두에게 보이므로, 틀린 이름을 관리자가 고칠 수 있게 한다."""
    not_implemented()


@router.patch("/place-labels/{place_id}", summary="[구현 전] 장소 이름 고치기", responses=NOT_YET)
async def update_place_label(place_id: str) -> None:
    not_implemented()


@router.get("/usage", summary="[구현 전] API 사용량 · 비용", responses=NOT_YET)
async def usage() -> None:
    """오늘 비용과 무료 한도 대비."""
    not_implemented()


@router.get("/spot-stats", summary="[구현 전] 장소 이용 집계", responses=NOT_YET)
async def spot_stats() -> None:
    """많이 담긴 큐레이션 밖 장소 — 큐레이션 추가 후보."""
    not_implemented()
