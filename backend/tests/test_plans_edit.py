"""필터 바꾸기 · 초안 삭제 · 확정 일정 수정하기."""

import datetime as dt
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import login
from tests.test_verify_api import _setup

from app.domains.plans import service as plans_service
from app.domains.plans.models import Plan
from app.main import app


def teardown_function() -> None:
    app.dependency_overrides.clear()  # _setup 이 끼운 가짜 경로 API 를 뺀다


def _new_plan(client: TestClient, area_id: int) -> str:
    return client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]


def test_필터는_보낸_칸만_바꾼다(client: TestClient, area_id: int):
    plan = _new_plan(client, area_id)
    res = client.patch(
        f"/api/plans/{plan}/filters", json={"date": "2026-12-24", "end_time": "18:00"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["date"] == "2026-12-24" and body["end_time"] == "18:00:00"
    assert body["start_time"] == "09:00:00"  # 안 보낸 칸은 그대로
    # 비울 수 없는 칸에 null 을 보내면 그대로 둔다
    body = client.patch(f"/api/plans/{plan}/filters", json={"start_time": None}).json()
    assert body["start_time"] == "09:00:00"


def test_없는_지역이면_400_남의_일정이면_404(client: TestClient, area_id: int):
    plan = _new_plan(client, area_id)
    assert client.patch(f"/api/plans/{plan}/filters", json={"area_id": 999999}).status_code == 400
    client.cookies.clear()
    assert client.patch(f"/api/plans/{plan}/filters", json={}).status_code == 404


@pytest.mark.parametrize("change", [{"date": "2026-12-25"}, {"end_time": "17:00"}])
def test_검증한_뒤_날짜나_시각을_바꾸면_다시_검증해야_한다(
    client: TestClient, db: Session, area_id: int, change: dict
):
    plan = _setup(client, db, area_id)
    client.post(f"/api/plans/{plan}/verify")
    assert client.patch(f"/api/plans/{plan}/filters", json=change).status_code == 200
    assert client.get(f"/api/plans/{plan}").json()["stage"] == "editing"
    login(db, client)
    assert client.post(f"/api/plans/{plan}/confirm").status_code == 409


def test_확인_카드를_기다리는_중에는_지울_수_없다(client: TestClient, db: Session, area_id: int):
    plan = _new_plan(client, area_id)
    db.get(Plan, uuid.UUID(plan)).pending_confirm_at = dt.datetime.now(dt.UTC)
    db.commit()
    assert client.delete(f"/api/plans/{plan}").status_code == 409


def test_초안은_지우고_확정된_일정은_못_지운다(client: TestClient, db: Session, area_id: int):
    draft = _new_plan(client, area_id)
    assert client.delete(f"/api/plans/{draft}").status_code == 204
    assert client.get(f"/api/plans/{draft}").status_code == 404

    plan = _setup(client, db, area_id)
    client.post(f"/api/plans/{plan}/verify")
    login(db, client)
    client.post(f"/api/plans/{plan}/confirm")
    assert client.delete(f"/api/plans/{plan}").status_code == 409
    assert client.patch(f"/api/plans/{plan}/filters", json={}).status_code == 409


def test_확정_일정을_수정하면_트레이를_복사한_초안이_생기고_확정하면_원본을_대신한다(
    client: TestClient, db: Session, area_id: int
):
    plan = _setup(client, db, area_id)
    assert client.post(f"/api/plans/{plan}/revise").status_code == 409  # 확정 전
    client.post(f"/api/plans/{plan}/verify")
    login(db, client)
    client.post(f"/api/plans/{plan}/confirm")

    res = client.post(f"/api/plans/{plan}/revise")
    assert res.status_code == 201
    draft = res.json()
    assert draft["stage"] == "result" and draft["plan_id"] != plan
    assert [i["place_id"] for i in draft["tray"]["items"]] == ["a", "b"]
    assert draft["last_verify"] is not None  # 확정본의 검증 결과를 그대로 들고 시작

    # 이미 수정 중인 초안이 있으면 고르게 한다
    assert client.post(f"/api/plans/{plan}/revise").status_code == 409
    same = client.post(f"/api/plans/{plan}/revise", json={"mode": "continue"}).json()
    assert same["plan_id"] == draft["plan_id"]
    fresh = client.post(f"/api/plans/{plan}/revise", json={"mode": "restart"}).json()
    assert fresh["plan_id"] != draft["plan_id"]
    assert client.get(f"/api/plans/{draft['plan_id']}").status_code == 404

    # 트레이를 고치고 다시 검증해 확정하면 원래 확정본을 대신한다
    client.delete(f"/api/plans/{fresh['plan_id']}/tray/b")
    client.post(f"/api/plans/{fresh['plan_id']}/verify")
    assert client.post(f"/api/plans/{fresh['plan_id']}/confirm").status_code == 200
    confirmed = client.get("/api/me/plans").json()["confirmed"]
    assert [p["plan_id"] for p in confirmed] == [fresh["plan_id"]]


def test_수정하기를_동시에_두_번_눌러도_500이_아니라_409(
    client: TestClient, db: Session, area_id: int, monkeypatch: pytest.MonkeyPatch
):
    plan = _setup(client, db, area_id)
    client.post(f"/api/plans/{plan}/verify")
    login(db, client)
    client.post(f"/api/plans/{plan}/confirm")
    assert client.post(f"/api/plans/{plan}/revise").status_code == 201
    # 두 번째 요청이 「초안 없음」으로 본 순간을 흉내 낸다(첫 요청이 아직 안 끝났을 때)
    monkeypatch.setattr(plans_service, "_revise_draft_of", lambda db, plan_id: None)
    assert client.post(f"/api/plans/{plan}/revise").status_code == 409
