import uuid

from fastapi.testclient import TestClient


def _create(client: TestClient, area_id: int, **body) -> dict:
    res = client.post("/api/plans", json={"area_id": area_id, **body})
    assert res.status_code == 201, res.text
    return res.json()


def test_일정을_만들면_201과_빈_트레이와_익명_쿠키를_준다(client: TestClient, area_id: int):
    res = client.post("/api/plans", json={"area_id": area_id})
    assert res.status_code == 201
    body = res.json()
    assert body["stage"] == "editing"
    assert body["filters"]["start_time"] == "09:00:00"
    assert body["filters"]["allowed_modes"] == ["walk", "transit"]
    assert body["filters"]["area_id"] == area_id
    assert body["tray"] == {"plan_id": body["plan_id"], "tray_version": 0, "items": []}
    assert body["last_verify"] is None
    cookie = res.headers["set-cookie"]
    assert "tabidori_anon=" in cookie and "HttpOnly" in cookie and "samesite=lax" in cookie.lower()


def test_쿠키가_있으면_새로_만들지_않고_같은_주인으로_만든다(client: TestClient, area_id: int):
    first = client.post("/api/plans", json={"area_id": area_id})
    second = client.post("/api/plans", json={"area_id": area_id})
    assert "set-cookie" in first.headers
    assert "set-cookie" not in second.headers
    assert client.get(f"/api/plans/{first.json()['plan_id']}").status_code == 200


def test_내_일정은_불러온다(client: TestClient, area_id: int):
    plan = _create(client, area_id, date="2026-12-24")
    res = client.get(f"/api/plans/{plan['plan_id']}")
    assert res.status_code == 200
    assert res.json()["filters"]["date"] == "2026-12-24"


def test_다른_쿠키로_남의_일정을_부르면_404(
    client: TestClient, other_client: TestClient, area_id: int
):
    plan = _create(client, area_id)
    other_client.post("/api/plans", json={"area_id": area_id})  # 상대도 자기 쿠키가 있다
    res = other_client.get(f"/api/plans/{plan['plan_id']}")
    assert res.status_code == 404
    assert res.json() == {"detail": "일정이 없거나 내 일정이 아니에요"}


def test_쿠키를_지어내도_남의_일정은_열리지_않는다(
    client: TestClient, other_client: TestClient, area_id: int
):
    plan = _create(client, area_id)
    real = client.cookies.get("tabidori_anon")
    forged = real.split(".")[0] + ".AAAAAAAAAAAAAAAAAAAAAAAA"
    other_client.cookies.set("tabidori_anon", forged)
    assert other_client.get(f"/api/plans/{plan['plan_id']}").status_code == 404


def test_없는_일정은_404(client: TestClient, area_id: int):
    _create(client, area_id)
    assert client.get(f"/api/plans/{uuid.uuid4()}").status_code == 404


def test_지역이_없으면_422_없는_지역이면_400(client: TestClient, area_id: int):
    assert client.post("/api/plans", json={}).status_code == 422
    res = client.post("/api/plans", json={"area_id": area_id + 999})
    assert res.status_code == 400
