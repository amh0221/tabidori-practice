from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.factories import curated_spot, login

from app.domains.spots import service as spots_service
from app.domains.spots.models import CuratedSpot, CuratedSpotTag, Tag
from app.domains.verify.clients import get_travel_clients
from app.main import app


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


def test_검증하면_진행을_스트림으로_보내고_결과를_저장한다(
    client: TestClient, db: Session, area_id: int
):
    plan = _setup(client, db, area_id)
    res = client.post(f"/api/plans/{plan}/verify")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    assert res.text.count("event: progress") == 5 and "event: end" in res.text

    result = client.get(f"/api/plans/{plan}/result").json()
    mine = result["patterns"][0]
    assert mine["kind"] == "mine"
    assert [v["type"] for v in mine["violations"]] == ["closed_day"]
    assert result["bottleneck"] == "니조성은(는) 이날 쉬는 날이에요"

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
