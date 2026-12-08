"""지역 목록은 DB(areas)에서 온다. DB 가 필요하다."""

from sqlalchemy import text

from app.domains.areas.service import get_area_names


def test_지역_목록은_번호_이름_착지_좌표를_번호_순으로_준다(client, db):
    db.execute(
        text(
            "insert into areas (area_id, name_ko, latitude, longitude) values"
            " (2, '교토', 35.0035, 135.768), (1, '오사카', 34.6873, 135.5259)"
        )
    )
    db.commit()
    res = client.get("/api/areas")
    assert res.status_code == 200
    assert res.json() == [
        {"area_id": 1, "name": "오사카", "lat": 34.6873, "lng": 135.5259},
        {"area_id": 2, "name": "교토", "lat": 35.0035, "lng": 135.768},
    ]


def test_받아_적기는_같은_목록의_이름을_쓴다(client, area_id, db):
    assert get_area_names(db) == ["교토"]
