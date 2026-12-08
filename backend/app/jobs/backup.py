"""DB 백업. pg_dump 로 파일 하나를 만들고, 보관 기간이 지난 백업 파일은 지운다.

비밀번호는 명령줄에 넣지 않고 PGPASSWORD 환경변수로만 넘긴다 — 명령줄은 다른 프로그램에 보인다.
"""

import datetime as dt
import os
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import settings

KST = dt.timezone(dt.timedelta(hours=9))
PREFIX = "tabidori-"
SUFFIX = ".dump"

Runner = Callable[[Sequence[str], dict[str, str]], None]


def _run(args: Sequence[str], env: dict[str, str]) -> None:
    subprocess.run(args, env=env, check=True, capture_output=True)


def pg_dump_command(database_url: str, out: Path) -> tuple[list[str], dict[str, str]]:
    """pg_dump 명령과 환경변수. -Fc: 압축된 형식(pg_restore 로 되살린다)."""
    url = make_url(database_url)
    args = [settings.pg_dump_path, "-Fc", "--no-owner", "-f", str(out)]
    if url.host:
        args += ["-h", url.host]
    if url.port:
        args += ["-p", str(url.port)]
    if url.username:
        args += ["-U", url.username]
    args.append(url.database or "")
    env = {**os.environ}
    if url.password:
        env["PGPASSWORD"] = url.password
    return args, env


def make_backup(
    now: dt.datetime | None = None, run: Runner = _run, folder: Path | None = None
) -> Path:
    """백업 파일 경로를 돌려준다. pg_dump 가 실패하면 반쯤 쓴 파일을 남기지 않는다."""
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL 이 없어 백업할 수 없어요")
    folder = folder or Path(settings.backup_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = (now or dt.datetime.now(KST)).astimezone(KST).strftime("%Y%m%d-%H%M%S")
    out = folder / f"{PREFIX}{stamp}{SUFFIX}"
    args, env = pg_dump_command(settings.database_url, out)
    try:
        run(args, env)
    except Exception:
        out.unlink(missing_ok=True)
        raise
    return out


def delete_old_backups(now: dt.datetime | None = None, folder: Path | None = None) -> list[Path]:
    """보관 기간(BACKUP_KEEP_DAYS)이 지난 백업 파일을 지우고, 지운 파일을 돌려준다.
    이 작업이 만든 이름(tabidori-….dump)만 지운다 — 같은 폴더의 다른 파일은 건드리지 않는다."""
    folder = folder or Path(settings.backup_dir)
    if not folder.exists():
        return []
    cutoff = (now or dt.datetime.now(KST)) - dt.timedelta(days=settings.backup_keep_days)
    gone = []
    for f in folder.glob(f"{PREFIX}*{SUFFIX}"):
        made = dt.datetime.fromtimestamp(f.stat().st_mtime, KST)
        if made < cutoff:
            f.unlink()
            gone.append(f)
    return gone
