import datetime as dt

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.factories import curated_spot, login

from app.domains.spots import service as spots_service
from app.domains.spots.clients import PlaceDetails, get_places_client
from app.domains.spots.models import CuratedSpot, CuratedSpotTag, Tag
from app.domains.verify import service as verify_service
from app.domains.verify.clients import get_travel_clients
from app.main import app
from tabidori_contracts.spots import OpeningHours


class Off:
    enabled = False

    def minutes(self, *a):
        return None

    def rain_likely(self, *a):
        return False


class FakeClients:
    routes = navitime = weather = Off()


def _setup(client: TestClient, db: Session, area_id: int, date: str = "2026-12-23") -> str:
    app.dependency_overrides[get_travel_clients] = FakeClients
    curated_spot(db, area_id, "a", "기요미즈데라", lat=34.9949, lng=135.785)
    curated_spot(
        db,
        area_id,
        "b",
        "니조성",
        lat=35.0142,
        lng=135.7482,
        hours=[("01-01", "12-31", [0, 1, 3, 4, 5, 6], "08:45", "16:00")],  # 수요일 휴무
    )
    plan = client.post("/api/plans", json={"area_id": area_id, "date": date}).json()["plan_id"]
    for p in ["a", "b"]:
        client.post(f"/api/plans/{plan}/tray", json={"place_id": p})
    return plan


def teardown_function() -> None:
    app.dependency_overrides.clear()


def test_검증하면_결과를_바로_주고_30분_보관한다(client: TestClient, db: Session, area_id: int):
    plan = _setup(client, db, area_id)
    res = client.post(f"/api/plans/{plan}/verify")
    assert res.status_code == 200
    result = res.json()
    mine = result["patterns"][0]
    assert mine["kind"] == "mine"
    assert mine["violations"] == [
        {"place_id": "b", "rule": "closed_day", "detail": "니조성은 이날 쉬는 날이에요"}
    ]
    assert result["bottleneck"] == "니조성은 이날 쉬는 날이에요"
    # 휴관일은 순서로 못 고친다 — 지킬 순서가 없고, 빼면 되는 곳을 알려 준다
    assert result["has_bottleneck"] is True
    assert result["drop_suggestion"]["dropped_place_ids"] == ["b"]
    assert result["drop_suggestion"]["message"] == "니조성을 빼면 이 순서로 돼요"
    assert client.get(f"/api/plans/{plan}/result").json() == result

    p = client.get(f"/api/plans/{plan}").json()
    assert p["stage"] == "result"
    assert p["last_verify"]["violation_count"] == 1
    assert p["last_verify"]["tray_version"] == p["tray"]["tray_version"]


def test_날짜가_없거나_트레이가_비면_400(client: TestClient, db: Session, area_id: int):
    plan = client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
    assert client.post(f"/api/plans/{plan}/verify").status_code == 400
    client.patch(f"/api/plans/{plan}/filters", json={"date": "2026-12-23"})
    assert client.post(f"/api/plans/{plan}/verify").status_code == 400


def test_검증_전_결과는_409(client: TestClient, db: Session, area_id: int):
    plan = _setup(client, db, area_id)
    assert client.get(f"/api/plans/{plan}/result").status_code == 409


def test_트레이를_바꾸면_다시_검증해야_한다(client: TestClient, db: Session, area_id: int):
    plan = _setup(client, db, area_id)
    client.post(f"/api/plans/{plan}/verify")
    client.patch(f"/api/plans/{plan}/tray/a", json={"dwell_min": 120})
    p = client.get(f"/api/plans/{plan}").json()
    assert p["last_verify"]["tray_version"] != p["tray"]["tray_version"]
    login(db, client)
    assert client.post(f"/api/plans/{plan}/confirm").status_code == 409


def test_확정은_로그인이_필요하고_캘린더_링크를_준다(client: TestClient, db: Session, area_id: int):
    plan = _setup(client, db, area_id)
    client.post(f"/api/plans/{plan}/verify")
    assert client.post(f"/api/plans/{plan}/confirm").status_code == 401
    login(db, client)
    res = client.post(f"/api/plans/{plan}/confirm")
    assert res.status_code == 200
    body = res.json()
    assert body["plan"]["stage"] == "confirmed"
    assert body["calendar_url"].startswith("https://calendar.google.com/calendar/render?")
    assert "20261223T090000" in body["calendar_url"]
    # 확정한 뒤에는 트레이를 못 바꾸고, 마이페이지 확정 목록에 나온다
    assert client.post(f"/api/plans/{plan}/tray", json={"place_id": "c"}).status_code == 409
    assert len(client.get("/api/me/plans").json()["confirmed"]) == 1


class FakePlaces:
    """큐레이션 밖 장소의 좌표 · 영업시간. 몇 번 불렀는지 센다."""

    enabled = True
    calls = 0

    def details(self, place_id: str) -> PlaceDetails:
        FakePlaces.calls += 1
        return PlaceDetails(
            latitude=35.0,
            longitude=135.77,
            hours=[
                OpeningHours(
                    start_md="01-01",
                    end_md="12-31",
                    dows=[0, 1, 3, 4, 5, 6],  # 수요일 휴무
                    open_time=dt.time(9),
                    close_time=dt.time(17),
                )
            ],
        )


def test_큐레이션_밖_장소도_Places_영업시간으로_휴관일을_판정한다(
    client: TestClient, db: Session, area_id: int
):
    app.dependency_overrides[get_travel_clients] = FakeClients
    app.dependency_overrides[get_places_client] = FakePlaces
    FakePlaces.calls = 0
    plan = client.post("/api/plans", json={"area_id": area_id, "date": "2026-12-23"}).json()[
        "plan_id"
    ]
    client.post(f"/api/plans/{plan}/tray", json={"place_id": "google-only"})
    first = client.post(f"/api/plans/{plan}/verify").json()
    assert [v["rule"] for v in first["patterns"][0]["violations"]] == ["closed_day"]
    # 30분 안에 다시 검증하면 Places 를 또 부르지 않는다(session_cache)
    client.post(f"/api/plans/{plan}/verify")
    assert FakePlaces.calls == 1


def test_계산_중_예상_못_한_오류는_503(client: TestClient, db: Session, area_id: int, monkeypatch):
    plan = _setup(client, db, area_id)

    def boom(*a, **kw):
        raise RuntimeError("뜻밖의 오류")

    monkeypatch.setattr(verify_service, "compute", boom)
    assert client.post(f"/api/plans/{plan}/verify").status_code == 503
    # 검증 중에 멈춰 있지 않고 다시 누를 수 있다
    assert client.get(f"/api/plans/{plan}").json()["stage"] == "editing"


def test_실내_태그가_없으면_실외로_본다(db: Session, area_id: int):
    indoor = Tag(tag_group="facility", name_ko="실내")
    db.add(indoor)
    db.flush()
    curated_spot(db, area_id, "museum", "교토 국립박물관")
    curated_spot(db, area_id, "temple", "기요미즈데라")
    museum = db.scalar(select(CuratedSpot).where(CuratedSpot.place_id == "museum"))
    db.add(CuratedSpotTag(spot_id=museum.spot_id, tag_id=indoor.tag_id))
    db.commit()
    infos = spots_service.spot_infos(db, ["museum", "temple", "google-only"])
    assert infos["museum"].outdoor is False
    assert infos["temple"].outdoor is True
    assert infos["google-only"].outdoor is False  # 큐레이션 밖은 태그가 없어 판정하지 않는다


def test_8곳이면_다른_순서를_찾지_않았다고_알린다(client: TestClient, db: Session, area_id: int):
    app.dependency_overrides[get_travel_clients] = FakeClients
    plan = client.post("/api/plans", json={"area_id": area_id, "date": "2026-12-23"}).json()[
        "plan_id"
    ]
    for i in range(8):
        client.post(f"/api/plans/{plan}/tray", json={"place_id": f"p{i}"})
    res = client.post(f"/api/plans/{plan}/verify").json()
    assert res["searched_orders"] is False and len(res["patterns"]) == 1
