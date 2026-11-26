from fastapi.testclient import TestClient

from app.main import app


def test_카테고리_목록은_6개다():
    res = TestClient(app).get("/api/categories")
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 6
    assert body[0] == {"code": "sight", "name_ko": "관광지"}
