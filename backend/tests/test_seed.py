"""마이그레이션이 넣는 기본 데이터(지역 2개 · 태그 18개)."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domains.spots.models import Area, Tag

BACKEND = Path(__file__).resolve().parents[1]


def test_지역과_태그가_들어_있다(db: Session):
    # 다른 테스트가 표를 비우므로, 0004 를 한 번 되돌렸다 다시 올려서 기본 데이터를 확인한다
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    command.downgrade(cfg, "0003")
    command.upgrade(cfg, "head")

    areas = {a.name_ko: (a.latitude, a.longitude) for a in db.scalars(select(Area))}
    assert areas == {"오사카": (34.6873, 135.5259), "교토": (35.0035, 135.768)}
    counts = dict(db.execute(select(Tag.tag_group, func.count()).group_by(Tag.tag_group)).all())
    assert counts == {"scenery": 5, "season": 5, "facility": 4, "audience": 4}
