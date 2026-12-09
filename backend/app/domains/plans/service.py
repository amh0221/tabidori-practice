"""일정. plans 표는 이 도메인이 주인이고, 다른 도메인은 이 함수들로 읽고 바꾼다."""

import datetime as dt
import uuid

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict, NotFound
from app.domains.plans.models import Plan
from app.domains.spots import service as spots_service
from app.domains.tray import service as tray_service
from tabidori_contracts.plans import (
    CreatePlanRequest,
    MyPlanItem,
    MyPlansResponse,
    PlanFilters,
    PlanResponse,
    VerifySummary,
)


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


NOT_MINE = "일정이 없거나 내 일정이 아니에요"


def create_plan(db: Session, anon_id: uuid.UUID, body: CreatePlanRequest) -> Plan:
    if not spots_service.area_exists(db, body.area_id):
        raise BadRequest("없는 여행 지역이에요")
    plan = Plan(
        anon_session_id=anon_id,
        filter_area_id=body.area_id,
        date=body.date,
        allowed_modes=list(body.allowed_modes),
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


def get_owned(
    db: Session, plan_id: uuid.UUID, anon_id: uuid.UUID | None, user_id: uuid.UUID | None
) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise NotFound(NOT_MINE)
    by_cookie = anon_id is not None and plan.anon_session_id == anon_id
    by_login = user_id is not None and plan.owner_id == user_id
    if not (by_cookie or by_login):
        raise NotFound(NOT_MINE)
    return plan


def filters_of(plan: Plan) -> PlanFilters:
    return PlanFilters(
        plan_id=plan.plan_id,
        date=plan.date,
        start_time=plan.start_time,
        end_time=plan.end_time,
        allowed_modes=plan.allowed_modes,  # type: ignore[arg-type]
        area_id=plan.filter_area_id,
    )


def to_response(db: Session, plan: Plan) -> PlanResponse:
    last = None
    if plan.verified_at is not None and plan.verified_tray_version is not None:
        last = VerifySummary(
            verified_at=plan.verified_at,
            violation_count=len(plan.violations or []),
            tray_version=plan.verified_tray_version,
        )
    return PlanResponse(
        plan_id=plan.plan_id,
        stage=plan.status,  # type: ignore[arg-type]
        filters=filters_of(plan),
        tray=tray_service.get_tray(db, plan),
        last_verify=last,
    )


def claim_anon_plans(db: Session, anon_id: uuid.UUID | None, user_id: uuid.UUID) -> int:
    """로그인하면 이 브라우저가 로그인 전에 만든 일정에 계정을 붙인다. 붙인 일정 수를 돌려준다.

    로그아웃하면 익명 쿠키를 지우므로(#66), 붙여 두지 않으면 다시 로그인했을 때 초안이 안 보인다.
    이미 주인(계정)이 있는 일정은 건드리지 않는다 — 공용 PC 에서 앞사람 일정을 가져가지 않게.
    다만 공용 PC 에서 A 가 로그인 없이 만든 초안(주인 없음)은
    같은 브라우저로 로그인한 B 계정에 붙는다. 이전에도 같은 쿠키라 B 가 열 수 있었으니
    새 구멍은 아니다(로그아웃하면 쿠키가 지워진다).
    익명 쿠키 ID 는 남겨 둔다(같은 브라우저에서 로그아웃 전까지는 그대로 열리게).
    """
    if anon_id is None:
        return 0
    result = db.execute(
        update(Plan)
        .where(Plan.anon_session_id == anon_id, Plan.owner_id.is_(None))
        .values(owner_id=user_id)
    )
    db.commit()
    return result.rowcount or 0


def list_my_plans(db: Session, user_id: uuid.UUID, anon_id: uuid.UUID | None) -> MyPlansResponse:
    cond = Plan.owner_id == user_id
    if anon_id is not None:
        cond = or_(cond, Plan.anon_session_id == anon_id)
    plans = db.scalars(select(Plan).where(cond)).all()
    first = tray_service.first_places(db, [p.plan_id for p in plans])
    counts = tray_service.counts(db, [p.plan_id for p in plans])
    names = spots_service.names_of(db, [p for p in first.values() if p])

    def item(p: Plan) -> MyPlanItem:
        pid = first.get(p.plan_id)
        return MyPlanItem(
            plan_id=p.plan_id,
            stage=p.status,  # type: ignore[arg-type]
            date=p.date,
            area_id=p.filter_area_id,
            spot_count=counts.get(p.plan_id, 0),
            first_spot=names[pid][0] if pid else None,
            last_active_at=p.last_active_at,
        )

    confirmed = sorted(
        (p for p in plans if p.status == "confirmed"), key=lambda p: p.date or dt.date.max
    )
    drafts = sorted(
        (p for p in plans if p.status != "confirmed"), key=lambda p: p.last_active_at, reverse=True
    )
    return MyPlansResponse(confirmed=[item(p) for p in confirmed], drafts=[item(p) for p in drafts])


# ── 검증 · 확정 도메인이 쓰는 함수 ──
def begin_verifying(db: Session, plan: Plan) -> None:
    """두 탭이 동시에 눌러도 한쪽만 시작하게 조건부로 바꾼다."""
    if plan.status == "confirmed":
        raise Conflict("확정된 일정이에요")
    if plan.pending_confirm_at is not None:
        raise Conflict("확인 카드에 먼저 답해 주세요")
    if plan.date is None:
        raise BadRequest("여행 날짜를 먼저 정해 주세요")
    if tray_service.counts(db, [plan.plan_id]).get(plan.plan_id, 0) == 0:
        raise BadRequest("트레이가 비어 있어요")
    done = db.execute(
        update(Plan)
        .where(Plan.plan_id == plan.plan_id, Plan.status.in_(["editing", "result"]))
        .values(status="verifying")
    )
    if done.rowcount == 0:  # type: ignore[attr-defined]
        db.rollback()
        raise Conflict("이미 검증 중이에요")
    db.commit()
    db.refresh(plan)


def finish_verifying(
    db: Session, plan: Plan, tray_version: int, violations: list[dict], has_bottleneck: bool
) -> None:
    plan.status = "result"
    plan.verified_at = _now()
    plan.verified_tray_version = tray_version
    plan.violations = violations
    plan.has_bottleneck = has_bottleneck
    plan.last_active_at = _now()
    db.commit()


def fail_verifying(db: Session, plan: Plan) -> None:
    db.rollback()
    plan.status = "editing" if plan.verified_at is None else "result"
    db.commit()


def confirm(db: Session, plan: Plan, user_id: uuid.UUID) -> Plan:
    if plan.status == "confirmed":
        raise Conflict("이미 확정된 일정이에요")
    if plan.verified_at is None or plan.status != "result":
        raise Conflict("검증한 뒤에 확정할 수 있어요")
    if plan.verified_tray_version != plan.tray_version:
        raise Conflict("검증한 뒤에 트레이가 바뀌었어요 — 다시 검증해 주세요")
    old_id = plan.replaces_plan_id
    plan.owner_id = user_id
    plan.status = "confirmed"
    plan.confirmed_at = _now()
    plan.replaces_plan_id = None
    if old_id is not None:
        old = db.get(Plan, old_id)
        if old is not None:
            db.delete(old)
    db.commit()
    db.refresh(plan)
    return plan
