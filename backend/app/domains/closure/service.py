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


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def to_check(row: LoopAResult) -> ClosureCheck:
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
        if row is not None and (row.status == "checking" or (fresh and not force)):
            out[place_id] = to_check(row)
            continue
        started += 1
        values = _demo_result() if settings.loopa_mode == "demo" else {"status": "checking"}
        stmt = insert(LoopAResult).values(place_id=place_id, date=date, started_at=_now(), **values)
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["place_id", "date"],
                set_={"started_at": _now(), "badge": None, "quote": None, **values},
            )
        )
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
