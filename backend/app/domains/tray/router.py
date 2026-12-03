from fastapi import APIRouter

from app.core.db import DbSession
from app.core.stub import err
from app.domains.plans.deps import OwnedPlan
from app.domains.tray import service
from tabidori_contracts.tray import (
    MAX_SPOTS,
    AddSpotRequest,
    ReorderRequest,
    TrayResponse,
    UpdateTrayItemRequest,
)

# 트레이를 바꾸는 API 는 모두 같은 편집 함수(tray/service.py)를 거친다.
# 채팅의 담기 · 빼기 · 순서 도구(MCP)도 같은 함수를 쓴다
router = APIRouter(prefix="/api/plans/{plan_id}", tags=["트레이"])

NOT_MINE = err(
    "일정이 없거나 내 일정이 아님 — 남의 일정이 있다는 것도 알리지 않게 403 이 아니라 404"
)
WAITING_CARD = err("확인 카드 대기 중 · 검증 중 · 확정된 일정")


@router.post(
    "/tray",
    summary="스팟 담기",
    response_model=TrayResponse,
    status_code=201,
    responses={
        400: err(f"이미 {MAX_SPOTS}곳을 담음"),
        404: NOT_MINE,
        409: err("이미 담긴 장소 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
def add_spot(plan: OwnedPlan, body: AddSpotRequest, db: DbSession) -> TrayResponse:
    """맨 뒤에 담는다. 7곳째부터는 화면이 「권장 6곳」을 한 번 안내한다.
    날짜가 있으면 그 장소의 임시휴무 확인을 시작한다(임시휴무 확인 이슈 #45 에서 붙인다)."""
    return service.add_spot(db, plan, body)


@router.delete(
    "/tray/{place_id}",
    summary="스팟 빼기",
    response_model=TrayResponse,
    responses={404: err("일정 또는 그 장소가 트레이에 없음"), 409: WAITING_CARD},
)
def remove_spot(plan: OwnedPlan, place_id: str, db: DbSession) -> TrayResponse:
    """빼고 나서 뒤의 순서를 당긴다.
    앞 스팟의 직접 고른 이동수단은 다음 스팟이 바뀌었으니 지운다."""
    return service.remove_spot(db, plan, place_id)


@router.put(
    "/tray/order",
    summary="순서 바꾸기",
    response_model=TrayResponse,
    responses={
        400: err("보낸 목록이 지금 트레이와 장소 구성이 다름"),
        404: NOT_MINE,
        409: err("tray_version 이 지금과 다름 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
def reorder(plan: OwnedPlan, body: ReorderRequest, db: DbSession) -> TrayResponse:
    """드래그 결과의 새 순서. 다음 스팟이 그대로인 구간은 직접 고른 이동수단을 유지하고,
    다음 스팟이 바뀐 구간만 자동으로 되돌린다."""
    return service.reorder(db, plan, body)


@router.patch(
    "/tray/{place_id}",
    summary="체류시간 · 이동수단 바꾸기",
    response_model=TrayResponse,
    responses={404: err("일정 또는 그 장소가 트레이에 없음"), 409: WAITING_CARD},
)
def update_tray_item(
    plan: OwnedPlan, place_id: str, body: UpdateTrayItemRequest, db: DbSession
) -> TrayResponse:
    """결과 화면 편집. 보낸 칸만 바꾸고, null 이면 기본 규칙으로 되돌린다.
    트레이 버전이 올라가서 화면이 「다시 검증하기」를 띄운다."""
    return service.update_item(db, plan, place_id, body)


@router.post(
    "/undo",
    summary="되돌리기",
    response_model=TrayResponse,
    responses={
        404: NOT_MINE,
        409: err("되돌릴 편집이 없음 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
def undo(plan: OwnedPlan, db: DbSession) -> TrayResponse:
    """직전 편집 하나를 되돌린다."""
    return service.undo(db, plan)
