"""API 목록 — 자리만 깔아 둔 API 가 명세에 제대로 나오고, 부르면 501 인지."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
SPEC = app.openapi()
PLAN = uuid4()

# 구현하면 이 목록에서 뺀다 — 남아 있으면 「구현 전」이라는 뜻
NOT_YET = [
    ("post", "/api/plans", {"area_id": 1}),  # 필수 칸이 비면 501 보다 먼저 422 가 난다
    ("get", f"/api/plans/{PLAN}", None),
    ("patch", f"/api/plans/{PLAN}/filters", {}),
    ("post", f"/api/plans/{PLAN}/tray", {"place_id": "ChIJ_test"}),
    ("delete", f"/api/plans/{PLAN}/tray/ChIJ_test", None),
    ("put", f"/api/plans/{PLAN}/tray/order", {"place_ids": ["ChIJ_test"], "tray_version": 1}),
    ("patch", f"/api/plans/{PLAN}/tray/ChIJ_test", {"dwell_min": 90}),
    ("post", f"/api/plans/{PLAN}/undo", None),
    ("post", f"/api/plans/{PLAN}/recheck", {}),
    ("get", "/api/me", None),
    ("get", "/api/spots", None),
    ("post", f"/api/plans/{PLAN}/verify", None),
    ("get", "/api/admin/spots", None),
]


@pytest.mark.parametrize(("method", "path", "body"), NOT_YET)
def test_구현_전_API는_501을_돌려준다(method, path, body):
    res = client.request(method, path, json=body)
    assert res.status_code == 501
    assert res.json() == {"detail": "아직 구현 전이에요"}


def _operations():
    for path, item in SPEC["paths"].items():
        for method, op in item.items():
            yield method, path, op


def test_모든_API에_요약과_묶음이_있다():
    for method, path, op in _operations():
        assert op.get("summary"), f"{method} {path} 요약 없음"
        assert op.get("tags"), f"{method} {path} 묶음 없음"


def test_501_표시와_요약_표시가_같이_움직인다():
    # 구현하고 [구현 전]만 지우거나 NOT_YET 만 빼면 /docs 가 거짓말을 한다
    for method, path, op in _operations():
        stub = op["summary"].startswith(("[구현 전]", "[견본]"))
        assert ("501" in op["responses"]) == stub, f"{method} {path}"


def test_견본은_요청_응답_오류가_명세에_나온다():
    op = SPEC["paths"]["/api/plans/{plan_id}/tray"]["post"]
    assert op["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/AddSpotRequest"
    )
    assert op["responses"]["201"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/TrayResponse"
    )
    assert {"400", "404", "409", "422"} <= op["responses"].keys()


def test_잘못된_요청은_구현_전이어도_422로_먼저_거른다():
    res = client.post(f"/api/plans/{PLAN}/tray", json={"place_id": ""})
    assert res.status_code == 422
