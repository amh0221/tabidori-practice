"""스팟 찾기. 카테고리는 고정값이라 화면용 목록은 여기에 둔다(DB 에도 같은 6개가 있다)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.spots.models import Area, CuratedSpot, PlaceLabel
from tabidori_contracts.spots import Category

CATEGORIES = [
    Category(code="sight", name_ko="관광지"),
    Category(code="activity", name_ko="액티비티"),
    Category(code="shopping", name_ko="쇼핑"),
    Category(code="restaurant", name_ko="맛집"),
    Category(code="cafe", name_ko="카페"),
    Category(code="etc", name_ko="기타"),
]


def list_categories() -> list[Category]:
    return CATEGORIES


# ── 다른 도메인이 쓰는 함수 ──
def area_exists(db: Session, area_id: int) -> bool:
    return db.get(Area, area_id) is not None


def names_of(db: Session, place_ids: list[str]) -> dict[str, tuple[str, bool]]:
    """장소 ID → (한국어 이름, 큐레이션인가). 큐레이션 → 이름표 → 장소 ID 순으로 찾는다."""
    out: dict[str, tuple[str, bool]] = {}
    if not place_ids:
        return out
    for pid, name in db.execute(
        select(CuratedSpot.place_id, CuratedSpot.name_ko).where(CuratedSpot.place_id.in_(place_ids))
    ):
        out[pid] = (name, True)
    rest = [p for p in place_ids if p not in out]
    if rest:
        for pid, name in db.execute(
            select(PlaceLabel.place_id, PlaceLabel.name_ko).where(PlaceLabel.place_id.in_(rest))
        ):
            out[pid] = (name, False)
    for p in place_ids:
        out.setdefault(p, (p, False))
    return out
