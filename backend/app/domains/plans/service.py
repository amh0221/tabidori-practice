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
    UpdateFiltersRequest,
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


def update_filters(db: Session, plan: Plan, body: UpdateFiltersRequest) -> PlanFilters:
    """보낸 칸만 바꾼다(null 이면 비우기 — 비울 수 없는 칸은 그대로)."""
    if plan.status == "confirmed":
        raise Conflict("확정된 일정은 [수정하기]로 고쳐 주세요")
    if plan.status == "verifying" or plan.pending_confirm_at is not None:
        raise Conflict("검증 중이거나 확인 카드를 기다리는 중이에요")
    sent = body.model_dump(exclude_unset=True)
    if "date" in sent and sent["date"] != plan.date and plan.status == "result":
        raise Conflict("검증한 뒤에는 날짜를 바꿀 수 없어요")
    if sent.get("area_id") is not None and not spots_service.area_exists(db, sent["area_id"]):
        raise BadRequest("없는 여행 지역이에요")
    changed_rules = False
    for key, value in sent.items():
        if key in ("start_time", "allowed_modes") and value is None:
            continue  # 비울 수 없는 칸은 null 이면 그대로 둔다
        column = "filter_area_id" if key == "area_id" else key
        if getattr(plan, column) != value and key in ("start_time", "end_time", "allowed_modes"):
            changed_rules = True
        setattr(plan, column, value)
    if changed_rules and plan.status == "result":
        # 시각 · 이동수단이 바뀌면 지난 검증 결과로는 확정할 수 없다 — 다시 검증하게
        plan.status = "editing"
    plan.last_active_at = _now()
    db.commit()
    return filters_of(plan)


def delete_draft(db: Session, plan: Plan) -> None:
    """초안을 지운다. 트레이는 외래키(CASCADE)로 함께 지워진다.
    TODO(배포): 에이전트 대화 스레드(스레드 ID = 일정 ID)도 같이 지워야 한다
    (Postgres 체크포인터로 바꿀 때)."""
    if plan.status == "confirmed":
        raise Conflict("확정된 일정은 지울 수 없어요")
    if plan.status == "verifying":
        raise Conflict("검증 중에는 지울 수 없어요")
    db.delete(plan)
    db.commit()


def revise(db: Session, plan: Plan, mode: str | None) -> Plan:
    """확정본을 복사해 수정용 초안(결과 단계)을 만든다. 확정본 하나당 수정 중인 초안은 하나.
    수정 초안을 확정하면 confirm 이 원래 확정본을 지우고 그 자리를 대신한다."""
    if plan.status != "confirmed":
        raise Conflict("확정된 일정만 수정할 수 있어요")
    draft = db.scalar(select(Plan).where(Plan.replaces_plan_id == plan.plan_id))
    if draft is not None:
        if mode is None:
            raise Conflict("수정 중인 초안이 이미 있어요 — 이어서 할지 처음부터 할지 골라 주세요")
        if mode == "continue":
            return draft
        db.delete(draft)
        db.flush()
    copy = Plan(
        owner_id=plan.owner_id,
        date=plan.date,
        start_time=plan.start_time,
        end_time=plan.end_time,
        allowed_modes=list(plan.allowed_modes),
        filter_area_id=plan.filter_area_id,
        # 확정본의 검증 결과를 그대로 들고 결과 단계에서 시작한다(트레이를 고치면 다시 검증)
        status="result",
        tray_version=0,
        verified_tray_version=0,
        verified_at=plan.verified_at,
        has_bottleneck=plan.has_bottleneck,
        violations=plan.violations,
        replaces_plan_id=plan.plan_id,
    )
    db.add(copy)
    db.flush()
    tray_service.copy_tray(db, plan.plan_id, copy.plan_id)
    db.commit()
    db.refresh(copy)
    return copy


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
