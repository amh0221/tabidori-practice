import uuid
from urllib.parse import parse_qs, urlparse

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import login

from app.domains.auth.clients import GoogleAccount, GoogleOAuthClient, get_google_client
from app.main import app


class FakeGoogle:
    enabled = True

    def login_url(self, redirect_uri: str, state: str) -> str:
        return f"https://accounts.google.com/?state={state}"

    def account(self, code: str, redirect_uri: str) -> GoogleAccount:
        return GoogleAccount(sub="g-42", email="me@example.com")


def test_로그인_전에는_200에_logged_in_false(client: TestClient, db: Session):
    assert client.get("/api/me").json() == {"logged_in": False, "user": None}


def test_Google_로그인을_마치면_세션_쿠키가_생긴다(client: TestClient, db: Session):
    app.dependency_overrides[get_google_client] = FakeGoogle
    try:
        start = client.get("/api/auth/google/login", follow_redirects=False)
        assert start.status_code == 302
        state = start.headers["location"].split("state=")[1]
        done = client.get(
            "/api/auth/google/callback",
            params={"code": "c", "state": state},
            follow_redirects=False,
        )
    finally:
        app.dependency_overrides.clear()
    assert done.status_code == 302
    me = client.get("/api/me").json()
    assert me["logged_in"] is True and me["user"]["email"] == "me@example.com"
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").json()["logged_in"] is False


def test_state_가_다르면_400(client: TestClient, db: Session):
    app.dependency_overrides[get_google_client] = FakeGoogle
    try:
        client.get("/api/auth/google/login", follow_redirects=False)
        res = client.get("/api/auth/google/callback", params={"code": "c", "state": "가짜"})
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 400


def test_키가_없으면_로그인_시작은_503(client: TestClient, db: Session):
    # .env 에 진짜 키가 있어도 결과가 같게 키 없는 클라이언트로 바꿔 끼운다
    app.dependency_overrides[get_google_client] = lambda: GoogleOAuthClient("", "")
    try:
        res = client.get("/api/auth/google/login", follow_redirects=False)
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 503


def test_내_일정_목록은_로그인_전_초안도_함께(client: TestClient, db: Session, area_id: int):
    assert client.get("/api/me/plans").status_code == 401
    client.post("/api/plans", json={"area_id": area_id})
    login(db, client)
    body = client.get("/api/me/plans").json()
    assert len(body["drafts"]) == 1 and body["confirmed"] == []


def test_탈퇴하면_로그인이_풀린다(client: TestClient, db: Session):
    login(db, client)
    assert client.delete("/api/me").status_code == 204
    assert client.get("/api/me").json()["logged_in"] is False


def _start(client: TestClient) -> str:
    start = client.get("/api/auth/google/login", follow_redirects=False)
    return parse_qs(urlparse(start.headers["location"]).query)["state"][0]


def test_Google_화면에서_취소하면_화면으로_돌아간다(client: TestClient, db: Session):
    app.dependency_overrides[get_google_client] = FakeGoogle
    try:
        state = _start(client)
        res = client.get(
            "/api/auth/google/callback",
            params={"error": "access_denied", "state": state},
            follow_redirects=False,
        )
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 302
    assert res.headers["location"].endswith("login=cancelled")
    assert client.get("/api/me").json()["logged_in"] is False


def test_코드가_만료되면_화면으로_돌아간다(client: TestClient, db: Session):
    expired = httpx.MockTransport(lambda req: httpx.Response(400, json={"error": "invalid_grant"}))
    google = GoogleOAuthClient("id", "secret", transport=expired)
    app.dependency_overrides[get_google_client] = lambda: google
    try:
        state = _start(client)
        res = client.get(
            "/api/auth/google/callback",
            params={"code": "old", "state": state},
            follow_redirects=False,
        )
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 302
    assert res.headers["location"].endswith("login=failed")
    assert client.get("/api/me").json()["logged_in"] is False


def _login_flow(client: TestClient, next_path: str | None, **callback) -> str:
    app.dependency_overrides[get_google_client] = FakeGoogle
    try:
        params = {"next": next_path} if next_path is not None else {}
        start = client.get("/api/auth/google/login", params=params, follow_redirects=False)
        state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
        done = client.get(
            "/api/auth/google/callback",
            params={"state": state, **({"code": "c"} if not callback else callback)},
            follow_redirects=False,
        )
    finally:
        app.dependency_overrides.clear()
    return done.headers["location"]


def test_로그인하면_보던_화면으로_돌아간다(client: TestClient, db: Session):
    assert _login_flow(client, "/plans/abc?tab=tray").endswith("/plans/abc?tab=tray")


def test_취소해도_보던_화면으로_돌아간다(client: TestClient, db: Session):
    assert _login_flow(client, "/plans/abc", error="access_denied").endswith(
        "/plans/abc?login=cancelled"
    )


def test_다른_사이트로는_돌려보내지_않는다(client: TestClient, db: Session):
    for evil in ["https://evil.example", "//evil.example", "/\\evil.example", "evil"]:
        location = _login_flow(client, evil)
        assert "evil" not in location, evil


def test_로그아웃하면_익명_쿠키도_지운다(client: TestClient, db: Session, area_id: int):
    plan = client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
    assert client.get(f"/api/plans/{plan}").status_code == 200
    login(db, client)
    client.post("/api/auth/logout")
    assert client.get(f"/api/plans/{plan}").status_code == 404


def test_리디렉션_URI_설정값이_있으면_그걸_쓴다(client: TestClient, db: Session, monkeypatch):
    from app.core.config import settings

    seen: list[str] = []

    class Spy(FakeGoogle):
        def login_url(self, redirect_uri: str, state: str) -> str:
            seen.append(redirect_uri)
            return super().login_url(redirect_uri, state)

    monkeypatch.setattr(
        settings, "google_oauth_redirect_uri", "https://tabidori.example/api/auth/google/callback"
    )
    app.dependency_overrides[get_google_client] = Spy
    try:
        client.get("/api/auth/google/login", follow_redirects=False)
    finally:
        app.dependency_overrides.clear()
    assert seen == ["https://tabidori.example/api/auth/google/callback"]


def test_로그인하면_로그인_전에_만든_일정이_계정에_붙는다(
    client: TestClient, db: Session, area_id: int
):
    plan = client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
    _login_flow(client, None)
    client.post("/api/auth/logout")  # 익명 쿠키도 지워진다(#66)
    assert client.get(f"/api/plans/{plan}").status_code == 404
    _login_flow(client, None)  # 같은 계정으로 다시 로그인
    assert client.get(f"/api/plans/{plan}").status_code == 200
    assert [p["plan_id"] for p in client.get("/api/me/plans").json()["drafts"]] == [plan]


def test_이미_다른_계정의_일정은_가져가지_않는다(client: TestClient, db: Session, area_id: int):
    from app.domains.me.models import User
    from app.domains.plans import service as plans_service
    from app.domains.plans.models import Plan

    plan = client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
    other = User(google_sub="g-other", email="other@example.com")
    db.add(other)
    db.commit()
    db.get(Plan, uuid.UUID(plan)).owner_id = other.user_id  # 앞사람이 로그인해 붙여 둔 일정
    db.commit()
    _login_flow(client, None)  # 같은 브라우저(같은 익명 쿠키)로 다른 사람이 로그인
    db.expire_all()
    assert db.get(Plan, uuid.UUID(plan)).owner_id == other.user_id
    assert plans_service.claim_anon_plans(db, None, other.user_id) == 0
