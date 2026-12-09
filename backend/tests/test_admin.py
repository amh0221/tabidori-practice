"""관리자 API — 스팟 · 태그 · 지역 · 장소 이름표 · 장소 집계."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import curated_spot, login

from app.domains.spots.models import PlaceLabel, Tag

SPOT = {
    "place_id": "ChIJ-kinkaku",
    "name_ko": "금각사",
    "name_ja": "金閣寺",
    "category": "sight",
    "latitude": 35.0394,
    "longitude": 135.7292,
    "dwell_min": 60,
    "hours": [
        {
            "start_md": "01-01",
            "end_md": "12-31",
            "dows": [0, 1, 2, 3, 4, 5, 6],
            "open_time": "09:00",
            "close_time": "17:00",
        }
    ],
    "tickets": [{"label": "일반", "price_adult": 500, "price_child": 300}],
    "hours_checked_at": "2026-12-01",
}


@pytest.fixture
def admin(client: TestClient, db: Session) -> TestClient:
    login(db, client, role="admin", sub="g-admin")
    return client


def test_로그인_안_했으면_401_관리자가_아니면_403(client: TestClient, db: Session):
    assert client.get("/api/admin/spots").status_code == 401
    login(db, client)
    assert client.get("/api/admin/spots").status_code == 403


def test_스팟을_등록하고_고치고_지운다(admin: TestClient, db: Session, area_id: int):
    tag = Tag(tag_group="facility", name_ko="실내-테스트")
    db.add(tag)
    db.commit()
    res = admin.post("/api/admin/spots", json={**SPOT, "area_id": area_id, "tag_ids": [tag.tag_id]})
    assert res.status_code == 201
    spot = res.json()
    assert spot["tag_ids"] == [tag.tag_id] and spot["tickets"][0]["price_adult"] == 500
    # 손님 화면에도 그대로 나온다
    detail = admin.get(f"/api/spots/{SPOT['place_id']}").json()
    assert detail["name_ko"] == "금각사" and detail["hours"][0]["close_time"] == "17:00:00"

    # 통째로 바꾸면 영업시간 · 입장권 · 태그도 보낸 것으로 바뀐다
    changed = {**SPOT, "area_id": area_id, "name_ko": "킨카쿠지", "hours": [], "tickets": []}
    res = admin.put(f"/api/admin/spots/{spot['spot_id']}", json=changed)
    assert res.status_code == 200
    body = res.json()
    assert body["name_ko"] == "킨카쿠지" and body["hours"] == [] and body["tag_ids"] == []

    assert admin.delete(f"/api/admin/spots/{spot['spot_id']}").status_code == 204
    assert admin.get(f"/api/admin/spots/{spot['spot_id']}").status_code == 404


def test_스팟을_지우거나_place_id를_바꿔도_트레이에_이름이_남는다(
    admin: TestClient, db: Session, area_id: int
):
    spot = admin.post("/api/admin/spots", json={**SPOT, "area_id": area_id}).json()
    # place_id 를 바꾸면 옛 place_id 에 이름표가 남는다
    moved = {**SPOT, "area_id": area_id, "place_id": "ChIJ-kinkaku-2"}
    assert admin.put(f"/api/admin/spots/{spot['spot_id']}", json=moved).status_code == 200
    old = db.get(PlaceLabel, SPOT["place_id"])
    assert old is not None and old.name_ko == "금각사"

    # 지우면 지금 place_id 에도 이름표가 남는다
    assert admin.delete(f"/api/admin/spots/{spot['spot_id']}").status_code == 204
    db.expire_all()
    label = db.get(PlaceLabel, "ChIJ-kinkaku-2")
    assert label is not None and (label.name_ko, label.name_ja) == ("금각사", "金閣寺")


def test_스팟은_같은_장소를_두_번_못_넣고_없는_지역_태그는_400(admin: TestClient, area_id: int):
    assert admin.post("/api/admin/spots", json={**SPOT, "area_id": area_id}).status_code == 201
    assert admin.post("/api/admin/spots", json={**SPOT, "area_id": area_id}).status_code == 409
    other = {**SPOT, "place_id": "other"}
    assert admin.post("/api/admin/spots", json={**other, "area_id": 999999}).status_code == 400
    bad_tag = {**other, "area_id": area_id, "tag_ids": [999999]}
    assert admin.post("/api/admin/spots", json=bad_tag).status_code == 400
    half = {**other, "area_id": area_id, "latitude": None}
    assert admin.post("/api/admin/spots", json=half).status_code == 400


def test_영업시간을_확인한_지_1년이_지나면_표시한다(admin: TestClient, db: Session, area_id: int):
    import datetime as dt

    curated_spot(db, area_id, "old", "오래됨", hours_checked_at=dt.date(2024, 1, 1))
    curated_spot(db, area_id, "never", "확인 안 함")
    db.commit()
    admin.post("/api/admin/spots", json={**SPOT, "area_id": area_id})
    rows = {r["place_id"]: r["hours_stale"] for r in admin.get("/api/admin/spots").json()}
    assert rows == {"old": True, "never": True, SPOT["place_id"]: False}


def test_태그는_이름이_겹치면_409_스팟에_붙어_있으면_못_지운다(
    admin: TestClient, db: Session, area_id: int
):
    tag = admin.post("/api/admin/tags", json={"name_ko": "노을", "tag_group": "scenery"}).json()
    again = {"name_ko": "노을", "tag_group": "scenery"}
    assert admin.post("/api/admin/tags", json=again).status_code == 409
    renamed = {"name_ko": "노을 명소", "tag_group": "scenery", "sort_order": 3}
    assert admin.patch(f"/api/admin/tags/{tag['tag_id']}", json=renamed).json()["sort_order"] == 3

    admin.post("/api/admin/spots", json={**SPOT, "area_id": area_id, "tag_ids": [tag["tag_id"]]})
    assert admin.delete(f"/api/admin/tags/{tag['tag_id']}").status_code == 409
    spot_id = admin.get("/api/admin/spots").json()[0]["spot_id"]
    admin.put(f"/api/admin/spots/{spot_id}", json={**SPOT, "area_id": area_id, "tag_ids": []})
    assert admin.delete(f"/api/admin/tags/{tag['tag_id']}").status_code == 204


def test_지역은_스팟이_남아_있으면_못_지운다(admin: TestClient, area_id: int):
    new = {"name_ko": "나라", "latitude": 34.685, "longitude": 135.805}
    area = admin.post("/api/admin/areas", json=new).json()
    assert area["name"] == "나라"
    assert admin.post("/api/admin/areas", json=new).status_code == 409
    moved = {**new, "latitude": 34.69}
    assert admin.patch(f"/api/admin/areas/{area['area_id']}", json=moved).json()["lat"] == 34.69

    admin.post("/api/admin/spots", json={**SPOT, "area_id": area["area_id"]})
    assert admin.delete(f"/api/admin/areas/{area['area_id']}").status_code == 409
    spot_id = admin.get("/api/admin/spots").json()[0]["spot_id"]
    admin.delete(f"/api/admin/spots/{spot_id}")
    assert admin.delete(f"/api/admin/areas/{area['area_id']}").status_code == 204


def test_장소_이름을_고치면_관리자_이름이_된다(admin: TestClient, db: Session):
    db.add(PlaceLabel(place_id="g-1", name_ko="잘못된 이름", name_ja="間違い"))
    db.commit()
    assert admin.get("/api/admin/place-labels").json()[0]["source"] == "claude"
    res = admin.patch("/api/admin/place-labels/g-1", json={"name_ko": "교토 타워"})
    assert res.json()["name_ko"] == "교토 타워" and res.json()["name_ja"] == "間違い"
    assert res.json()["source"] == "admin"
    assert admin.patch("/api/admin/place-labels/none", json={"name_ko": "x"}).status_code == 404


def test_많이_담긴_장소를_센다(admin: TestClient, db: Session, area_id: int):
    curated_spot(db, area_id, "cur", "큐레이션")
    db.commit()
    for places in (["cur", "out"], ["out"]):
        plan = admin.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
        for p in places:
            admin.post(f"/api/plans/{plan}/tray", json={"place_id": p})
    stats = admin.get("/api/admin/spot-stats").json()
    assert [(s["place_id"], s["tray_count"], s["is_curated"]) for s in stats] == [
        ("out", 2, False),
        ("cur", 1, True),
    ]
    only_new = admin.get("/api/admin/spot-stats", params={"curated": "false"}).json()
    assert [s["place_id"] for s in only_new] == ["out"]
