import sys

from sqlalchemy.orm import Session

from app.core.db import get_engine
from app.jobs import backup, cleanup

USAGE = "사용법: python -m app.jobs [cleanup | backup | all]"


def run_cleanup() -> None:
    with Session(get_engine()) as db:
        n = cleanup.delete_old_anon_plans(db)
        cached = cleanup.delete_expired_cache(db)
    print(f"오래된 비로그인 일정 {n}개를 지웠어요")
    print(f"기한이 지난 임시 보관 {cached}개를 지웠어요")


def run_backup() -> None:
    out = backup.make_backup()
    print(f"백업 파일: {out}")
    for f in backup.delete_old_backups():
        print(f"보관 기간이 지난 백업을 지웠어요: {f.name}")


def main(argv: list[str]) -> int:
    job = argv[0] if argv else ""
    if job not in ("cleanup", "backup", "all"):
        print(USAGE, file=sys.stderr)
        return 2
    if job in ("cleanup", "all"):
        run_cleanup()
    if job in ("backup", "all"):
        run_backup()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
