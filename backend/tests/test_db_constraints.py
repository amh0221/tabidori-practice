"""명세(DB 설계 SQL)의 제약이 DB 에 실제로 걸려 있는지."""

import datetime as dt
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from tests.factories import curated_spot

from app.domains.plans.models import Plan
from app.domains.spots.models import AdmissionTicket, CuratedHours, CuratedSpotTag, Tag


def _plan(client: TestClient, db: Session, area_id: int) -> Plan:
    res = client.post("/api/plans", json={"area_id": area_id, "allowed_modes": ["walk"]})
    return db.get(Plan, uuid.UUID(res.json()["plan_id"]))


def _rejected(db: Session) -> None:
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


NOW = dt.datetime(2026, 12, 4, tzinfo=dt.UTC)


def test_확정_상태와_확정_시각은_짝(client: TestClient, db: Session, area_id: int):
    plan = _plan(client, db, area_id)
    plan.confirmed_at = NOW
    _rejected(db)


def test_검증_칸은_통째로_저장(client: TestClient, db: Session, area_id: int):
    plan = _plan(client, db, area_id)
    plan.verified_at = NOW
    _rejected(db)


def test_결과_단계면_검증_기록_필수(client: TestClient, db: Session, area_id: int):
    plan = _plan(client, db, area_id)
    plan.status = "result"
    _rejected(db)


def test_검증을_통째로_넣으면_결과_단계로_갈_수_있다(client: TestClient, db: Session, area_id: int):
    plan = _plan(client, db, area_id)
    plan.status = "result"
    plan.verified_at = NOW
    plan.verified_tray_version = 0
    plan.has_bottleneck = False
    plan.violations = []
    db.commit()


def test_위반_목록은_배열(client: TestClient, db: Session, area_id: int):
    plan = _plan(client, db, area_id)
    plan.verified_at = NOW
    plan.verified_tray_version = 0
    plan.has_bottleneck = False
    plan.violations = {"kind": "closed_day"}
    _rejected(db)


def test_수정_초안은_자기_자신을_가리키지_않는다(client: TestClient, db: Session, area_id: int):
    plan = _plan(client, db, area_id)
    plan.replaces_plan_id = plan.plan_id
    _rejected(db)


def test_좌표는_반쪽이면_안_된다(db: Session, area_id: int):
    spot = curated_spot(db, area_id, "p1", "기요미즈데라")
    spot.longitude = None
    _rejected(db)


@pytest.mark.parametrize(("start_md", "dows"), [("3-1", [0]), ("13-40", [0]), ("01-01", [7])])
def test_영업시간_기간_형식과_요일(db: Session, area_id: int, start_md: str, dows: list[int]):
    spot = curated_spot(db, area_id, "p1", "기요미즈데라")
    db.add(
        CuratedHours(
            spot_id=spot.spot_id,
            start_md=start_md,
            end_md="12-31",
            dows=dows,
            open_time=dt.time(9),
            close_time=dt.time(17),
        )
    )
    _rejected(db)


def test_요금은_음수가_안_된다(db: Session, area_id: int):
    spot = curated_spot(db, area_id, "p1", "기요미즈데라")
    db.add(AdmissionTicket(spot_id=spot.spot_id, label="일반", price_adult=-1))
    _rejected(db)


def test_쓰이는_태그는_못_지운다(db: Session, area_id: int):
    spot = curated_spot(db, area_id, "p1", "기요미즈데라")
    tag = Tag(tag_group="scenery", name_ko="야경")
    db.add(tag)
    db.flush()
    db.add(CuratedSpotTag(spot_id=spot.spot_id, tag_id=tag.tag_id))
    db.commit()
    with pytest.raises(IntegrityError):
        db.execute(delete(Tag).where(Tag.tag_id == tag.tag_id))
    db.rollback()
