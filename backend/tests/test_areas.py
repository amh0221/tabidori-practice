from fastapi.testclient import TestClient

from app.domains.areas.service import list_area_names
from app.main import app


def test_지역_목록은_이름과_착지_좌표를_준다():
    res = TestClient(app).get("/api/areas")
    assert res.status_code == 200
    body = res.json()
    assert [a["name"] for a in body] == ["오사카", "교토"]
    for a in body:
        # 일본 본토 안
        assert 30 < a["lat"] < 46 and 128 < a["lng"] < 146


def test_받아_적기와_같은_목록을_쓴다():
    names = [a["name"] for a in TestClient(app).get("/api/areas").json()]
    assert names == list_area_names()
