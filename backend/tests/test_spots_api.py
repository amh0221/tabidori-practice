from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import curated_spot

from app.domains.spots.clients import FoundPlace, get_places_client
from app.domains.spots.models import CuratedSpotTag, Tag
from app.main import app


def test_큐레이션_목록은_지역_카테고리_태그로_거른다(client: TestClient, db: Session, area_id: int):
    a = curated_spot(db, area_id, "p1", "기요미즈데라")
    curated_spot(db, area_id, "p2", "니시키 시장", category_code="shopping")
    tag = Tag(tag_group="scenery", name_ko="야경")
    db.add(tag)
    db.flush()
    db.add(CuratedSpotTag(spot_id=a.spot_id, tag_id=tag.tag_id))
    db.commit()

    assert len(client.get("/api/spots", params={"area_id": area_id}).json()) == 2
    shops = client.get("/api/spots", params={"category": "shopping"}).json()
    assert [s["name_ko"] for s in shops] == ["니시키 시장"]
    tagged = client.get("/api/spots", params={"tag_id": tag.tag_id}).json()
    assert [s["place_id"] for s in tagged] == ["p1"]
    assert tagged[0]["tags"][0]["name_ko"] == "야경"


def test_스팟_상세는_영업시간과_그날_배지를_준다(client: TestClient, db: Session, area_id: int):
    curated_spot(
        db,
        area_id,
        "p1",
        "기요미즈데라",
        hours=[("01-01", "12-31", [0, 1, 2, 3, 4, 5, 6], "06:00", "18:00")],
    )
    detail = client.get("/api/spots/p1").json()
    assert detail["hours"][0]["open_time"] == "06:00:00"
    assert detail["closure"] is None
    assert client.get("/api/spots/없음").status_code == 404


def test_장소_검색은_키가_없으면_503_있으면_결과(client: TestClient, db: Session, area_id: int):
    curated_spot(db, area_id, "p1", "기요미즈데라")
    assert client.get("/api/places/search", params={"q": "카페"}).status_code == 503

    class FakePlaces:
        enabled = True

        def search(self, q: str) -> list[FoundPlace]:
            return [
                FoundPlace("p1", "清水寺", None, 35.0, 135.7),
                FoundPlace("x", "카페", "교토", 35.1, 135.8),
            ]

    app.dependency_overrides[get_places_client] = FakePlaces
    try:
        res = client.get("/api/places/search", params={"q": "카페"}).json()
    finally:
        app.dependency_overrides.clear()
    assert [(r["place_id"], r["is_curated"]) for r in res] == [("p1", True), ("x", False)]
