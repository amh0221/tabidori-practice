"""DB 를 쓰는 테스트의 준비.

TEST_DATABASE_URL 이 있어야 돈다. 개발 DB 를 지우지 않게 테스트 전용 DB 를 따로 쓴다.

    docker compose exec db createdb -U tabidori tabidori_test   # 처음 한 번
    TEST_DATABASE_URL=postgresql+psycopg://tabidori:tabidori@localhost:5432/tabidori_test
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_engine
from app.main import app

TEST_DB = os.environ.get("TEST_DATABASE_URL", "")
BACKEND = Path(__file__).resolve().parents[1]
# 카테고리는 마이그레이션이 넣는 고정값이라 테스트마다 지우지 않는다
KEEP = {"categories", "alembic_version"}


def _truncate() -> None:
    with get_engine().begin() as conn:
        names = [
            r[0]
            for r in conn.execute(text("select tablename from pg_tables where schemaname='public'"))
            if r[0] not in KEEP
        ]
        if names:
            conn.execute(text(f"TRUNCATE {', '.join(names)} RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def _migrated() -> Iterator[None]:
    if not TEST_DB:
        pytest.skip("TEST_DATABASE_URL 이 없어 DB 테스트를 건너뜀 (backend/tests/conftest.py 참고)")
    settings.database_url = TEST_DB
    get_engine.cache_clear()
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(cfg, "head")
    # 마이그레이션이 넣은 지역 · 태그도 비우고 시작한다 — 테스트는 필요한 것만 직접 넣는다
    _truncate()
    yield
    get_engine.cache_clear()


@pytest.fixture
def db(_migrated: None) -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session
    _truncate()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def other_client(db: Session) -> Iterator[TestClient]:
    """다른 브라우저(쿠키가 다른 사람)."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def area_id(db: Session) -> int:
    return _insert_area(db)


def _insert_area(
    db: Session, name: str = "교토", lat: float = 35.0035, lng: float = 135.768
) -> int:
    area = db.execute(
        text(
            "insert into areas (name_ko, latitude, longitude) values (:n, :lat, :lng)"
            " returning area_id"
        ),
        {"n": name, "lat": lat, "lng": lng},
    ).scalar_one()
    db.commit()
    return area
