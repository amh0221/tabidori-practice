from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings


def _plan(client: TestClient, area_id: int, date: str | None = "2026-12-24") -> str:
    body = {"area_id": area_id, **({"date": date} if date else {})}
    return client.post("/api/plans", json=body).json()["plan_id"]


def test_날짜가_없으면_다시_확인은_400(client: TestClient, area_id: int):
    plan = _plan(client, area_id, date=None)
    assert client.post(f"/api/plans/{plan}/recheck", json={}).status_code == 400


def test_다시_확인은_202와_남은_횟수(client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    client.post(f"/api/plans/{plan}/tray", json={"place_id": "A"})
    res = client.post(f"/api/plans/{plan}/recheck", json={})
    assert res.status_code == 202
    body = res.json()
    assert body["items"][0]["place_id"] == "A"
    assert body["items"][0]["closure"]["status"] == "checking"
    assert body["remaining"] == 29  # 담을 때 1번 시작 → 확인 중이라 합류, 새로 시작한 것 없음


def test_데모_모드면_바로_초록_배지(client: TestClient, area_id: int, monkeypatch):
    monkeypatch.setattr(settings, "loopa_mode", "demo")
    plan = _plan(client, area_id)
    res = client.post(f"/api/plans/{plan}/tray", json={"place_id": "A"})
    assert res.json()["items"][0]["closure"]["badge"] == "green"


def test_30회를_넘기면_429(client: TestClient, db: Session, area_id: int, monkeypatch):
    monkeypatch.setattr(settings, "loopa_mode", "demo")
    plan = _plan(client, area_id)
    client.post(f"/api/plans/{plan}/tray", json={"place_id": "A"})
    for _ in range(29):
        assert client.post(f"/api/plans/{plan}/recheck", json={}).status_code == 202
    assert client.post(f"/api/plans/{plan}/recheck", json={}).status_code == 429


def test_웹훅은_토큰이_맞아야_장부에_적는다(client: TestClient, area_id: int, monkeypatch):
    monkeypatch.setattr(settings, "webhook_token", "secret")
    plan = _plan(client, area_id)
    client.post(f"/api/plans/{plan}/tray", json={"place_id": "A"})
    body = {"place_id": "A", "date": "2026-12-24", "status": "done", "badge": "red"}
    url = "/api/webhooks/loop-a"
    assert client.post(url, json=body, headers={"X-Webhook-Token": "x"}).status_code == 401
    assert client.post(url, json=body, headers={"X-Webhook-Token": "secret"}).status_code == 204
    tray = client.get(f"/api/plans/{plan}").json()["tray"]
    assert tray["items"][0]["closure"]["badge"] == "red"


def test_실시간_알림은_지금_배지를_보내고_끝난다(client: TestClient, area_id: int, monkeypatch):
    monkeypatch.setattr(settings, "loopa_mode", "demo")
    monkeypatch.setattr(settings, "events_max_seconds", 0)
    plan = _plan(client, area_id)
    client.post(f"/api/plans/{plan}/tray", json={"place_id": "A"})
    res = client.get(f"/api/plans/{plan}/events")
    assert res.status_code == 200
    assert "event: badge" in res.text and '"badge":"green"' in res.text.replace(" ", "")
    assert res.text.rstrip().endswith("data: {}")
