from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import curated_spot

from app.core.config import settings
from tabidori_contracts.mcp_tools import TOOLS

TOKEN = "test-mcp-token"


@pytest.fixture
def token(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(settings, "mcp_token", TOKEN)
    return TOKEN


def _rpc(client: TestClient, method: str, params: dict | None = None, token: str = TOKEN):
    return client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
        },
    )


def _call(client: TestClient, name: str, **args: Any) -> dict:
    """도구를 부르고 결과를 돌려준다. 실패면 {"error": 문장}."""
    res = _rpc(client, "tools/call", {"name": name, "arguments": args})
    assert res.status_code == 200, res.text
    result = res.json()["result"]
    if result.get("isError"):
        # SDK 가 "Error executing tool <이름>: " 을 앞에 붙인다 — 서비스가 던진 문장만 남긴다
        return {"error": result["content"][0]["text"].split(": ", 1)[-1]}
    out = result["structuredContent"]
    # 목록을 돌려주는 도구는 {"result": [...]} 로 싸여 온다
    return out["result"] if set(out) == {"result"} else out


def test_토큰이_없으면_창구가_닫혀_있다(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "mcp_token", "")
    assert _rpc(client, "tools/list").status_code == 503


def test_토큰이_틀리면_401(client: TestClient, token: str):
    assert _rpc(client, "tools/list", token="wrong").status_code == 401
    assert client.post("/mcp", json={}).status_code == 401  # 토큰 없이


def test_약속한_11개_도구가_열려_있다(client: TestClient, token: str):
    tools = _rpc(client, "tools/list").json()["result"]["tools"]
    assert {t["name"] for t in tools} == set(TOOLS) and len(TOOLS) == 11
    readonly = {t["name"] for t in tools if t["annotations"]["readOnlyHint"]}
    assert readonly == {
        "list_areas", "list_tags", "list_categories", "list_spots",
        "get_spot", "search_places", "get_plan",
    }  # fmt: skip


def test_읽기_도구는_화면_API_와_같은_값을_준다(
    client: TestClient, db: Session, area_id: int, token: str
):
    curated_spot(db, area_id, "P1", "청수사")
    assert _call(client, "list_areas") == client.get("/api/areas").json()
    assert _call(client, "list_categories") == client.get("/api/categories").json()
    assert (
        _call(client, "list_spots", area_id=area_id)
        == client.get("/api/spots", params={"area_id": area_id}).json()
    )
    assert _call(client, "get_spot", place_id="P1")["place_id"] == "P1"
    assert _call(client, "get_spot", place_id="없음") == {"error": "큐레이션 스팟이 아니에요"}


def test_트레이를_담고_순서를_바꾸고_뺀다(client: TestClient, area_id: int, token: str):
    plan = client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
    for p in ["A", "B"]:
        tray = _call(client, "add_to_tray", plan_id=plan, place_id=p)
    assert [i["place_id"] for i in tray["items"]] == ["A", "B"]

    tray = _call(
        client, "reorder_tray", plan_id=plan,
        order={"place_ids": ["B", "A"], "tray_version": tray["tray_version"]},
    )  # fmt: skip
    assert [i["place_id"] for i in tray["items"]] == ["B", "A"]

    tray = _call(client, "update_tray_item", plan_id=plan, place_id="B", changes={"dwell_min": 90})
    assert tray["items"][0]["dwell_min"] == 90

    tray = _call(client, "remove_from_tray", plan_id=plan, place_id="B")
    assert [i["place_id"] for i in tray["items"]] == ["A"]

    # 화면이 다시 열어도 같은 트레이 — 같은 서비스 함수를 거쳤다
    assert (
        _call(client, "get_plan", plan_id=plan)["tray"]
        == client.get(f"/api/plans/{plan}").json()["tray"]
    )


def test_규칙을_어기면_그래프가_읽을_문장으로_실패한다(
    client: TestClient, area_id: int, token: str
):
    plan = client.post("/api/plans", json={"area_id": area_id}).json()["plan_id"]
    _call(client, "add_to_tray", plan_id=plan, place_id="A")
    assert _call(client, "add_to_tray", plan_id=plan, place_id="A") == {
        "error": "이미 담긴 장소예요"
    }
    missing = "00000000-0000-0000-0000-000000000000"
    assert _call(client, "get_plan", plan_id=missing) == {"error": "없는 일정이에요"}


def test_장소_검색은_키가_없으면_실패를_알린다(
    client: TestClient, token: str, monkeypatch: pytest.MonkeyPatch
):
    from app.domains.spots.clients import PlacesClient
    from app.mcp import server

    monkeypatch.setattr(server, "get_places_client", lambda: PlacesClient(""))
    plan = "00000000-0000-0000-0000-000000000001"
    out = _call(client, "search_places", plan_id=plan, query="교토 타워")
    assert "키" in out["error"]


def test_장소_검색_상한은_일정마다_따로_센다(
    client: TestClient, token: str, monkeypatch: pytest.MonkeyPatch
):
    from app.core.rate_limit import RateLimit
    from app.domains.spots.clients import FoundPlace
    from app.mcp import server

    class Places:
        enabled = True

        def search(self, query, near=None):
            return [FoundPlace("g1", "교토 타워", None, 35.0, 135.7)]

    limit = RateLimit(per_minute=1, per_day=100)
    monkeypatch.setattr(server, "get_places_client", lambda: Places())
    monkeypatch.setattr(server, "get_places_limit", lambda: limit)
    a = "00000000-0000-0000-0000-00000000000a"
    b = "00000000-0000-0000-0000-00000000000b"
    assert _call(client, "search_places", plan_id=a, query="타워")[0]["place_id"] == "g1"
    # 같은 일정은 1분 상한에 걸리지만, 다른 일정(다른 사람의 대화)은 막히지 않는다
    assert "error" in _call(client, "search_places", plan_id=a, query="타워")
    assert _call(client, "search_places", plan_id=b, query="타워")[0]["place_id"] == "g1"
