from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.factories import curated_spot, place_label


def _plan(client: TestClient, area_id: int, **body) -> str:
    return client.post("/api/plans", json={"area_id": area_id, **body}).json()["plan_id"]


def _add(client: TestClient, plan_id: str, place_id: str):
    return client.post(f"/api/plans/{plan_id}/tray", json={"place_id": place_id})


def _order(tray: dict) -> list[str]:
    return [i["place_id"] for i in tray["items"]]


def test_담기_순서_빼기_되돌리기(client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    for p in ["A", "B", "C"]:
        res = _add(client, plan, p)
        assert res.status_code == 201
    tray = res.json()
    assert _order(tray) == ["A", "B", "C"]
    assert [i["position"] for i in tray["items"]] == [1, 2, 3]
    assert tray["tray_version"] == 3

    res = client.put(
        f"/api/plans/{plan}/tray/order", json={"place_ids": ["C", "A", "B"], "tray_version": 3}
    )
    assert res.status_code == 200
    assert _order(res.json()) == ["C", "A", "B"]

    res = client.delete(f"/api/plans/{plan}/tray/A")
    assert _order(res.json()) == ["C", "B"]
    assert [i["position"] for i in res.json()["items"]] == [1, 2]

    res = client.post(f"/api/plans/{plan}/undo")
    assert res.status_code == 200
    assert _order(res.json()) == ["C", "A", "B"]
    assert client.post(f"/api/plans/{plan}/undo").status_code == 409  # 되돌리기는 한 번만


def test_같은_장소는_두_번_못_담고_10곳까지만(client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    assert _add(client, plan, "A").status_code == 201
    assert _add(client, plan, "A").status_code == 409
    for i in range(9):
        assert _add(client, plan, f"P{i}").status_code == 201
    res = _add(client, plan, "P10")
    assert res.status_code == 400
    assert res.json()["detail"] == "이미 10곳을 담았어요"


def test_순서_바꾸기는_버전이_다르면_409_구성이_다르면_400(client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    _add(client, plan, "A")
    _add(client, plan, "B")
    url = f"/api/plans/{plan}/tray/order"
    assert client.put(url, json={"place_ids": ["B", "A"], "tray_version": 1}).status_code == 409
    assert client.put(url, json={"place_ids": ["B", "X"], "tray_version": 2}).status_code == 400


def test_다음_스팟이_그대로인_구간만_직접_고른_이동수단을_유지한다(
    client: TestClient, area_id: int
):
    plan = _plan(client, area_id)
    for p in ["A", "B", "C"]:
        _add(client, plan, p)
    client.patch(f"/api/plans/{plan}/tray/A", json={"mode_to_next": "car"})
    res = client.patch(f"/api/plans/{plan}/tray/B", json={"mode_to_next": "walk"})
    version = res.json()["tray_version"]
    # A→B 는 그대로, B→C 는 B→(없음)으로 바뀜
    res = client.put(
        f"/api/plans/{plan}/tray/order",
        json={"place_ids": ["C", "A", "B"], "tray_version": version},
    )
    modes = {i["place_id"]: i["mode_to_next"] for i in res.json()["items"]}
    assert modes == {"C": None, "A": "car", "B": None}


def test_체류시간을_null_로_보내면_기본_규칙으로(client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    _add(client, plan, "A")
    res = client.patch(f"/api/plans/{plan}/tray/A", json={"dwell_min": 90})
    assert res.json()["items"][0]["dwell_min"] == 90
    res = client.patch(f"/api/plans/{plan}/tray/A", json={"dwell_min": None})
    assert res.json()["items"][0]["dwell_min"] is None


def test_이름은_큐레이션_이름표_장소ID_순으로_찾는다(client: TestClient, db: Session, area_id: int):
    curated_spot(db, area_id, "kiyomizu", "기요미즈데라")
    place_label(db, "cafe1", "근처 카페")
    plan = _plan(client, area_id)
    for p in ["kiyomizu", "cafe1", "unknown"]:
        res = _add(client, plan, p)
    items = res.json()["items"]
    assert [(i["name"], i["is_curated"]) for i in items] == [
        ("기요미즈데라", True),
        ("근처 카페", False),
        ("unknown", False),
    ]


def test_남의_일정_트레이는_404(client: TestClient, other_client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    other_client.post("/api/plans", json={"area_id": area_id})
    assert _add(other_client, plan, "A").status_code == 404
    assert other_client.post(f"/api/plans/{plan}/undo").status_code == 404
    assert other_client.delete(f"/api/plans/{plan}/tray/A").status_code == 404


def test_빈_장소_ID_는_422(client: TestClient, area_id: int):
    plan = _plan(client, area_id)
    assert client.post(f"/api/plans/{plan}/tray", json={"place_id": ""}).status_code == 422
