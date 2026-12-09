import datetime as dt
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.domains.me.models import User
from app.domains.plans.models import Plan
from app.domains.tray.models import TrayItemRow
from app.domains.verify.models import SessionCache
from app.jobs import backup, cleanup
from app.jobs.__main__ import main

NOW = dt.datetime(2026, 12, 8, 3, 0, tzinfo=dt.UTC)


def _plan(db: Session, days_ago: int, owner: User | None = None) -> uuid.UUID:
    plan = Plan(
        anon_session_id=None if owner else uuid.uuid4(),
        owner_id=owner.user_id if owner else None,
        last_active_at=NOW - dt.timedelta(days=days_ago),
    )
    db.add(plan)
    db.flush()
    db.add(TrayItemRow(plan_id=plan.plan_id, place_id="A", position=1))
    db.commit()
    return plan.plan_id


def test_30일_지난_비로그인_일정만_트레이와_함께_지운다(db: Session):
    user = User(google_sub="g-1", email="me@example.com")
    db.add(user)
    db.commit()
    old_anon = _plan(db, 31)
    new_anon = _plan(db, 29)
    old_mine = _plan(db, 400, owner=user)

    assert cleanup.delete_old_anon_plans(db, NOW) == 1

    left = set(db.scalars(select(Plan.plan_id)))
    assert left == {new_anon, old_mine}
    assert old_anon not in set(db.scalars(select(TrayItemRow.plan_id)))


def test_기한이_지난_임시_보관만_지운다(db: Session):
    plan = _plan(db, 1)
    db.add_all(
        [
            SessionCache(
                plan_id=plan, key="old", value={}, expires_at=NOW - dt.timedelta(minutes=1)
            ),
            SessionCache(
                plan_id=plan, key="new", value={}, expires_at=NOW + dt.timedelta(minutes=29)
            ),
        ]
    )
    db.commit()
    assert cleanup.delete_expired_cache(db, NOW) == 1
    assert list(db.scalars(select(SessionCache.key))) == ["new"]


def test_pg_dump_명령에_비밀번호를_넣지_않는다(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(settings, "pg_dump_path", "pg_dump")
    args, env = backup.pg_dump_command(
        "postgresql+psycopg://tabidori:s3cret@localhost:5432/tabidori", tmp_path / "x.dump"
    )
    assert args == [
        "pg_dump", "-Fc", "--no-owner", "-f", str(tmp_path / "x.dump"),
        "-h", "localhost", "-p", "5432", "-U", "tabidori", "tabidori",
    ]  # fmt: skip
    assert "s3cret" not in " ".join(args) and env["PGPASSWORD"] == "s3cret"


def test_백업은_한국시간_이름으로_남기고_실패하면_파일을_지운다(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(settings, "database_url", "postgresql+psycopg://u:p@h:5432/d")

    def ok(args, env):
        Path(args[args.index("-f") + 1]).write_bytes(b"dump")

    out = backup.make_backup(NOW, run=ok, folder=tmp_path)
    assert out.name == "tabidori-20261208-120000.dump" and out.read_bytes() == b"dump"

    def broken(args, env):
        Path(args[args.index("-f") + 1]).write_bytes(b"half")
        raise RuntimeError("pg_dump 실패")

    with pytest.raises(RuntimeError):
        backup.make_backup(NOW + dt.timedelta(hours=1), run=broken, folder=tmp_path)
    assert [f.name for f in tmp_path.iterdir()] == [out.name]


def test_보관_기간이_지난_백업만_지운다(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(settings, "backup_keep_days", 7)
    now = dt.datetime.now(backup.KST)
    old = tmp_path / "tabidori-old.dump"
    new = tmp_path / "tabidori-new.dump"
    other = tmp_path / "keep-me.txt"
    for f in (old, new, other):
        f.write_text("x")
    eight_days = (now - dt.timedelta(days=8)).timestamp()
    os.utime(old, (eight_days, eight_days))
    os.utime(other, (eight_days, eight_days))

    assert backup.delete_old_backups(now, folder=tmp_path) == [old]
    assert sorted(f.name for f in tmp_path.iterdir()) == ["keep-me.txt", "tabidori-new.dump"]


def test_명령_이름이_틀리면_사용법을_알려준다(capsys: pytest.CaptureFixture[str]):
    assert main(["모름"]) == 2
    assert "사용법" in capsys.readouterr().err


def _pg_dump_major() -> int | None:
    path = shutil.which("pg_dump")
    if path is None:
        return None
    out = subprocess.run([path, "--version"], capture_output=True, text=True).stdout
    m = re.search(r"(\d+)\.", out)
    return int(m.group(1)) if m else None


def test_진짜_pg_dump_로_백업_파일이_생긴다(
    db: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    # pg_dump 는 자기보다 새 DB 서버를 거절한다 — PC 마다 깔린 버전이 달라 맞을 때만 돌린다
    server = int(db.scalar(text("SHOW server_version_num")) or 0) // 10000
    dump = _pg_dump_major()
    if dump is None or dump < server:
        pytest.skip(f"pg_dump 가 없거나 DB 서버({server})보다 옛 버전({dump})")
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    out = backup.make_backup()
    assert out.exists() and out.stat().st_size > 0
