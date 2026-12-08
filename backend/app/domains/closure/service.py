"""임시휴무 확인 장부. 장소 × 날짜 하나에 한 줄이고, 여러 일정이 같은 줄을 함께 쓴다."""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.domains.closure.models import LoopAResult
from tabidori_contracts.closure import ClosureCheck
from tabidori_contracts.loop_a import LoopAWebhook

MAX_CHECKS_PER_PLAN = 30
REUSE_HOURS = 24
# 확인 중이 이보다 오래되면 워커가 죽었거나 웹훅이 안 온 것으로 보고 실패 처리한다(설계: 90초)
CHECK_TIMEOUT = dt.timedelta(seconds=90)
# 다시 시작할 때 지난 결과가 남지 않게 비우는 칸
_CLEARED: dict[str, object] = {
    "badge": None,
    "kind": None,
    "path": None,
    "quote": None,
    "rejected_quote": None,
    "source_url": None,
    "checked_at": None,
    "run_id": None,
    "thread_id": None,
}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _stale(row: LoopAResult) -> bool:
    return (
        row.status == "checking"
        and row.started_at is not None
        and _now() - row.started_at > CHECK_TIMEOUT
    )


def to_check(row: LoopAResult) -> ClosureCheck:
    if _stale(row):
        return ClosureCheck(status="failed", badge="white")
    return ClosureCheck(
        status=row.status,  # type: ignore[arg-type]
        badge=row.badge,  # type: ignore[arg-type]
        quote=row.quote,
        source_url=row.source_url,
        checked_at=row.checked_at,
    )


def get_closures(
    db: Session, place_ids: list[str], date: dt.date | None
) -> dict[str, ClosureCheck]:
    if date is None or not place_ids:
        return {}
    rows = db.scalars(
        select(LoopAResult).where(LoopAResult.place_id.in_(place_ids), LoopAResult.date == date)
    ).all()
    return {r.place_id: to_check(r) for r in rows}


def start_checks(
    db: Session, place_ids: list[str], date: dt.date, *, force: bool
) -> tuple[dict[str, ClosureCheck], int]:
    """확인을 시작한다. 24시간 안에 끝난 결과가 있으면 다시 쓰고(force 면 건너뜀),
    누가 이미 확인 중이면 그 확인에 합류한다. 돌려주는 숫자는 새로 시작한 확인 수."""
    started = 0
    out: dict[str, ClosureCheck] = {}
    for place_id in place_ids:
        row = db.get(LoopAResult, (place_id, date))
        fresh = (
            row is not None
            and row.status == "done"
            and row.checked_at is not None
            and _now() - row.checked_at < dt.timedelta(hours=REUSE_HOURS)
        )
        joinable = row is not None and row.status == "checking" and not _stale(row)
        if row is not None and (joinable or (fresh and not force)):
            out[place_id] = to_check(row)
            continue
        started += 1
        values = {
            **_CLEARED,
            **(_demo_result() if settings.loopa_mode == "demo" else {"status": "checking"}),
            "started_at": _now(),
        }
        stmt = insert(LoopAResult).values(place_id=place_id, date=date, **values)
        db.execute(stmt.on_conflict_do_update(index_elements=["place_id", "date"], set_=values))
        db.flush()
        out[place_id] = to_check(db.get(LoopAResult, (place_id, date)))  # type: ignore[arg-type]
        # 실제 확인은 Agent Server 의 Loop A 그래프가 하고,
        # 결과는 웹훅(/api/webhooks/loop-a)으로 온다
    return out, started


def _demo_result() -> dict[str, object]:
    # LOOPA_MODE=demo: Claude 를 부르지 않고 바로 「예외 없음」으로 끝낸다(시연 · 개발용)
    return {"status": "done", "badge": "green", "kind": "no_exception", "checked_at": _now()}


def save_webhook(db: Session, body: LoopAWebhook) -> None:
    values = body.model_dump(exclude={"place_id", "date"})
    values["checked_at"] = _now()
    stmt = insert(LoopAResult).values(place_id=body.place_id, date=body.date, **values)
    # 같은 실행 결과가 두 번 와도 장부에는 한 줄만 — 덮어쓰기라 몇 번 와도 결과가 같다
    db.execute(stmt.on_conflict_do_update(index_elements=["place_id", "date"], set_=values))
    db.commit()
