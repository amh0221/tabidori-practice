"""트레이 편집. 화면의 트레이 API 와 채팅의 담기 · 빼기 · 순서 도구(MCP)가 모두 이 함수를 거친다."""

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict, NotFound
from app.domains.closure import service as closure_service
from app.domains.spots import service as spots_service
from app.domains.tray.models import TrayItemRow
from tabidori_contracts.tray import (
    MAX_SPOTS,
    AddSpotRequest,
    ReorderRequest,
    TrayItem,
    TrayResponse,
    UpdateTrayItemRequest,
)


def _rows(db: Session, plan_id: uuid.UUID) -> list[TrayItemRow]:
    return list(
        db.scalars(
            select(TrayItemRow).where(TrayItemRow.plan_id == plan_id).order_by(TrayItemRow.position)
        )
    )


def get_tray(db: Session, plan: Any) -> TrayResponse:
    items = _rows(db, plan.plan_id)
    ids = [r.place_id for r in items]
    names = spots_service.names_of(db, ids)
    closures = closure_service.get_closures(db, ids, plan.date)
    return TrayResponse(
        plan_id=plan.plan_id,
        tray_version=plan.tray_version,
        items=[
            TrayItem(
                place_id=r.place_id,
                name=names[r.place_id].ko,
                name_ja=names[r.place_id].ja,
                is_curated=names[r.place_id].curated,
                position=r.position,
                dwell_min=r.dwell_min,
                mode_to_next=r.mode_to_next,  # type: ignore[arg-type]
                closure=closures.get(r.place_id),
            )
            for r in items
        ],
    )


def _lock_editable(db: Session, plan: Any) -> None:
    # 화면과 채팅(MCP)이 같은 트레이를 동시에 고쳐도 한 번에 하나씩 처리되게,
    # 일정 행을 잠그고 최신 값으로 다시 읽는다. 잠금은 commit 할 때 풀린다
    db.refresh(plan, with_for_update=True)
    if plan.status in ("confirmed", "verifying") or plan.pending_confirm_at is not None:
        raise Conflict("확인 카드 대기 중이거나, 검증 중이거나, 확정된 일정이에요")


def _snapshot(items: list[TrayItemRow]) -> list[dict[str, Any]]:
    return [
        {
            "place_id": r.place_id,
            "position": r.position,
            "dwell_min": r.dwell_min,
            "mode_to_next": r.mode_to_next,
        }
        for r in items
    ]


def _bump(plan: Any) -> None:
    # 트레이가 바뀌면 버전을 올리고, 30일 무활동 삭제 기준인 마지막 활동 시각도 갱신한다
    plan.tray_version += 1
    plan.last_active_at = dt.datetime.now(dt.UTC)


def _changed(plan: Any, before: list[dict[str, Any]]) -> None:
    # 되돌리기는 직전 편집 하나만 — 바뀌기 전 트레이를 통째로 남긴다
    plan.undo_snapshot = before
    _bump(plan)


def add_spot(db: Session, plan: Any, body: AddSpotRequest) -> TrayResponse:
    _lock_editable(db, plan)
    items = _rows(db, plan.plan_id)
    if any(r.place_id == body.place_id for r in items):
        raise Conflict("이미 담긴 장소예요")
    if len(items) >= MAX_SPOTS:
        raise BadRequest(f"이미 {MAX_SPOTS}곳을 담았어요")
    before = _snapshot(items)
    db.add(
        TrayItemRow(
            plan_id=plan.plan_id,
            place_id=body.place_id,
            position=len(items) + 1,
            dwell_min=body.dwell_min,
        )
    )
    _changed(plan, before)
    # 날짜가 있으면 그날 임시휴무 확인을 시작한다(24시간 안의 결과는 다시 씀 · 일정당 30회)
    if plan.date is not None and plan.loop_a_count < closure_service.MAX_CHECKS_PER_PLAN:
        _, started = closure_service.start_checks(db, [body.place_id], plan.date, force=False)
        plan.loop_a_count += started
    db.commit()
    return get_tray(db, plan)


def remove_spot(db: Session, plan: Any, place_id: str) -> TrayResponse:
    _lock_editable(db, plan)
    items = _rows(db, plan.plan_id)
    target = next((r for r in items if r.place_id == place_id), None)
    if target is None:
        raise NotFound("트레이에 없는 장소예요")
    before = _snapshot(items)
    rest = [r for r in items if r is not target]
    db.delete(target)
    for i, r in enumerate(rest, start=1):
        r.position = i
    # 앞 스팟이 직접 고른 이동수단은 다음 스팟이 바뀌었으니 지운다
    if target.position > 1:
        rest[target.position - 2].mode_to_next = None
    _changed(plan, before)
    db.commit()
    return get_tray(db, plan)


def reorder(db: Session, plan: Any, body: ReorderRequest) -> TrayResponse:
    _lock_editable(db, plan)
    if body.tray_version != plan.tray_version:
        raise Conflict("그 사이 트레이가 바뀌었어요 — 새 트레이로 다시 해 주세요")
    items = _rows(db, plan.plan_id)
    by_id = {r.place_id: r for r in items}
    if sorted(body.place_ids) != sorted(by_id):
        raise BadRequest("보낸 목록이 지금 트레이와 장소 구성이 달라요")
    before = _snapshot(items)
    old_next = {r.place_id: items[i + 1].place_id for i, r in enumerate(items[:-1])}
    for i, pid in enumerate(body.place_ids, start=1):
        by_id[pid].position = i
    for i, pid in enumerate(body.place_ids):
        new_next = body.place_ids[i + 1] if i + 1 < len(body.place_ids) else None
        # 다음 스팟이 그대로인 구간만 직접 고른 이동수단을 유지한다
        if old_next.get(pid) != new_next:
            by_id[pid].mode_to_next = None
    _changed(plan, before)
    db.commit()
    return get_tray(db, plan)


def update_item(db: Session, plan: Any, place_id: str, body: UpdateTrayItemRequest) -> TrayResponse:
    _lock_editable(db, plan)
    items = _rows(db, plan.plan_id)
    target = next((r for r in items if r.place_id == place_id), None)
    if target is None:
        raise NotFound("트레이에 없는 장소예요")
    before = _snapshot(items)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(target, key, value)  # null 이면 기본 규칙으로 되돌린다
    _changed(plan, before)
    db.commit()
    return get_tray(db, plan)


def undo(db: Session, plan: Any) -> TrayResponse:
    _lock_editable(db, plan)
    if not isinstance(plan.undo_snapshot, list):
        raise Conflict("되돌릴 편집이 없어요")
    db.execute(delete(TrayItemRow).where(TrayItemRow.plan_id == plan.plan_id))
    db.add_all(TrayItemRow(plan_id=plan.plan_id, **row) for row in plan.undo_snapshot)
    plan.undo_snapshot = None
    _bump(plan)
    db.commit()
    return get_tray(db, plan)


def rows(db: Session, plan_id: uuid.UUID) -> list[TrayItemRow]:
    """순서대로. 임시휴무 확인 · 검증이 쓴다."""
    return _rows(db, plan_id)


# ── 다른 도메인(내 일정 목록)이 쓰는 조회 ──
def counts(db: Session, plan_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not plan_ids:
        return {}
    q = (
        select(TrayItemRow.plan_id, func.count())
        .where(TrayItemRow.plan_id.in_(plan_ids))
        .group_by(TrayItemRow.plan_id)
    )
    return {pid: n for pid, n in db.execute(q)}


def first_places(db: Session, plan_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not plan_ids:
        return {}
    q = select(TrayItemRow.plan_id, TrayItemRow.place_id).where(
        TrayItemRow.plan_id.in_(plan_ids), TrayItemRow.position == 1
    )
    return {pid: place for pid, place in db.execute(q)}


# ── 확정 일정 수정하기가 쓰는 함수 ──
def copy_tray(db: Session, src: uuid.UUID, dst: uuid.UUID) -> None:
    """확정본의 트레이를 수정용 초안으로 그대로 옮겨 담는다(순서 · 체류시간 · 이동수단)."""
    db.add_all(
        TrayItemRow(
            plan_id=dst,
            place_id=r.place_id,
            position=r.position,
            dwell_min=r.dwell_min,
            mode_to_next=r.mode_to_next,
        )
        for r in _rows(db, src)
    )
