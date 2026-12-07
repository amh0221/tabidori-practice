import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import curated_spot

from app.core.errors import TooManyRequests
from app.core.rate_limit import RateLimit
from app.domains.spots.clients import (
    FoundPlace,
    PlacesClient,
    get_places_client,
    get_places_limit,
)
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


class FakePlaces:
    enabled = True
    near: tuple[float, float] | None = None

    def search(self, q: str, near: tuple[float, float] | None = None) -> list[FoundPlace]:
        FakePlaces.near = near
        return [
            FoundPlace("p1", "清水寺", None, 35.0, 135.7),
            FoundPlace("x", "카페", "교토", 35.1, 135.8),
        ]


@pytest.fixture
def places():
    """가짜 Places 와 넉넉한 호출 상한. 테스트가 끝나면 원래대로."""
    app.dependency_overrides[get_places_client] = FakePlaces
    app.dependency_overrides[get_places_limit] = lambda: RateLimit(100, 100)
    yield
    app.dependency_overrides.clear()


def test_장소_검색은_키가_없으면_503(client: TestClient, db: Session):
    app.dependency_overrides[get_places_client] = lambda: PlacesClient("")
    try:
        assert client.get("/api/places/search", params={"q": "카페"}).status_code == 503
    finally:
        app.dependency_overrides.clear()


def test_장소_검색은_큐레이션_여부를_알려준다(
    client: TestClient, db: Session, area_id: int, places
):
    curated_spot(db, area_id, "p1", "기요미즈데라")
    res = client.get("/api/places/search", params={"q": "카페"}).json()
    assert [(r["place_id"], r["is_curated"]) for r in res] == [("p1", True), ("x", False)]
    assert FakePlaces.near is None


def test_지역을_주면_그_근처를_먼저_찾는다(client: TestClient, db: Session, area_id: int, places):
    client.get("/api/places/search", params={"q": "카페", "area_id": area_id})
    assert FakePlaces.near == (35.0035, 135.768)  # 지역 착지 좌표


def test_너무_잦으면_429(client: TestClient, db: Session, places):
    limit = RateLimit(per_minute=2, per_day=100)
    app.dependency_overrides[get_places_limit] = lambda: limit
    for _ in range(2):
        assert client.get("/api/places/search", params={"q": "카페"}).status_code == 200
    assert client.get("/api/places/search", params={"q": "카페"}).status_code == 429


def test_하루_상한을_넘으면_429():
    limit = RateLimit(per_minute=100, per_day=2)
    limit.hit("a")
    limit.hit("b")
    with pytest.raises(TooManyRequests, match="오늘"):
        limit.hit("c")


@pytest.mark.parametrize(
    "fail",
    [
        lambda req: httpx.Response(403, json={"error": "API key not valid"}),
        lambda req: httpx.Response(429, json={"error": "quota"}),
        lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("느림", request=req)),
    ],
    ids=["키 오류", "한도 초과", "타임아웃"],
)
def test_Google_이_실패하면_503(client: TestClient, db: Session, fail):
    google = PlacesClient("key", transport=httpx.MockTransport(fail))
    app.dependency_overrides[get_places_client] = lambda: google
    app.dependency_overrides[get_places_limit] = lambda: RateLimit(100, 100)
    try:
        res = client.get("/api/places/search", params={"q": "카페"})
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 503


def test_공식_URL_없는_스팟도_상세를_준다(client: TestClient, db: Session, area_id: int):
    spot = curated_spot(db, area_id, "p1", "기요미즈데라")
    spot.official_url = None
    db.commit()
    res = client.get("/api/spots/p1")
    assert res.status_code == 200
    assert res.json()["official_url"] is None


def test_Google_이_JSON_이_아닌_200_을_주면_503(client: TestClient, db: Session):
    html = httpx.MockTransport(lambda req: httpx.Response(200, text="<html>"))
    app.dependency_overrides[get_places_client] = lambda: PlacesClient("key", transport=html)
    app.dependency_overrides[get_places_limit] = lambda: RateLimit(100, 100)
    try:
        res = client.get("/api/places/search", params={"q": "카페"})
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 503
