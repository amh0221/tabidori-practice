"""대화는 일정 주인만 — 익명 쿠키로 만든 일정을 그 쿠키로만 연다. DB 가 필요하다.

일정의 지역 · 날짜 · 이동수단이 에이전트까지 가는지도 본다.
"""

import datetime as dt
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from tests.conftest import _insert_area
from tests.factories import curated_spot
from tests.test_chat_start import create, events, found

from app.domains.chat.router import get_gateway
from app.main import app


class Gateway:
    def __init__(self) -> None:
        self.started_with = None
        self.claimed = False
        self.chunks: list = []

    async def claim_thread(self, plan_id):
        self.claimed = True
        return True

    async def release_thread(self, plan_id):
        pass

    async def first_view(self, plan_id, start):
        self.started_with = start
        for c in self.chunks:
            yield c


@pytest.fixture
def gw() -> Iterator[Gateway]:
    g = Gateway()
    app.dependency_overrides[get_gateway] = lambda: g
    yield g
    app.dependency_overrides.clear()


def make_plan(client: TestClient, area_id: int, **extra) -> str:
    res = client.post("/api/plans", json={"area_id": area_id, **extra})
    assert res.status_code == 201
    return res.json()["plan_id"]


def start(client: TestClient, plan_id: str):
    return client.post(f"/api/plans/{plan_id}/chat/start", json={})


def test_만든_일정의_지역_날짜_이동수단이_에이전트에_간다(client, area_id, gw):
    plan_id = make_plan(client, area_id, date="2027-04-03", allowed_modes=["car"])
    assert start(client, plan_id).status_code == 200
    assert gw.started_with.area == "교토"
    assert gw.started_with.date == dt.date(2027, 4, 3)
    assert gw.started_with.modes == ["car"]


def test_다른_브라우저는_남의_일정으로_대화를_못_연다(client, other_client, area_id, gw):
    plan_id = make_plan(client, area_id)
    other_client.cookies.set("tabidori_anon", "x")  # 도장이 틀린 쿠키도 주인이 아니다
    assert start(other_client, plan_id).status_code == 404
    # 스레드를 만들기 전에 거른다
    assert gw.claimed is False


def test_없는_일정은_404(client, area_id, gw):
    make_plan(client, area_id)  # 쿠키는 있다
    assert start(client, str(uuid.uuid4())).status_code == 404


def test_큐레이션_스팟을_후보로_넘긴다_다른_지역은_빼고(client, area_id, gw, db):
    other = _insert_area(db, "오사카", 34.69, 135.50)
    curated_spot(db, area_id, "P-tofu", "도후쿠지")
    curated_spot(db, other, "P-osaka", "오사카성")
    db.commit()
    plan_id = make_plan(client, area_id)
    assert start(client, plan_id).status_code == 200
    assert gw.started_with.area_id == area_id
    # 착지 좌표도 같이 — 그래프가 먼 검색 결과를 버리는 기준
    assert gw.started_with.area_center == (35.0035, 135.768)
    assert [s.id for s in gw.started_with.spots] == ["P-tofu"]


def test_그래프가_찾은_스팟의_이름을_남겨_트레이가_찾는다(client, area_id, gw, db):
    gw.chunks = [found("ChIJ-x", "산넨자카")]
    plan_id = make_plan(client, area_id)
    assert start(client, plan_id).status_code == 200
    res = client.post(f"/api/plans/{plan_id}/tray", json={"place_id": "ChIJ-x"})
    assert res.status_code == 201
    item = res.json()["items"][0]
    assert item["name"] == "산넨자카"
    assert item["name_ja"] == "산넨자카"  # 현지 표기도 같이 — 트레이 메모지에 쓴다


def test_관리자가_고친_이름은_덮지_않는다(client, area_id, gw, db):
    from sqlalchemy import text

    db.execute(
        text(
            "insert into place_labels (place_id, name_ko, name_ja, source)"
            " values ('ChIJ-x', '고친 이름', '直した', 'admin')"
        )
    )
    db.commit()
    gw.chunks = [found("ChIJ-x", "산넨자카")]
    plan_id = make_plan(client, area_id)
    start(client, plan_id)
    res = client.post(f"/api/plans/{plan_id}/tray", json={"place_id": "ChIJ-x"})
    assert res.json()["items"][0]["name"] == "고친 이름"


def test_답장도_주인만(client, other_client, area_id, gw):
    plan_id = make_plan(client, area_id)
    res = other_client.post(f"/api/plans/{plan_id}/chat", json={"text": "안녕"})
    assert res.status_code == 404


def test_다시_찾으면_카드도_이름표의_이름을_쓴다(client, area_id, gw, db):
    from sqlalchemy import text

    db.execute(
        text(
            "insert into place_labels (place_id, name_ko, name_ja, source)"
            " values ('ChIJ-x', '산넨자카', '産寧坂', 'admin')"
        )
    )
    db.commit()
    gw.chunks = [found("ChIJ-x", "넨넨자카"), create()]
    plan_id = make_plan(client, area_id)
    ev = events(start(client, plan_id))
    spot = ev[1]["message"]["updateDataModel"]["value"]["spots"]["ChIJ-x"]
    assert (spot["name"], spot["nameJa"]) == ("산넨자카", "産寧坂")
