from uuid import UUID

from fastapi import APIRouter

from app.core.stub import NOT_YET, err, not_implemented
from tabidori_contracts.tray import (
    MAX_SPOTS,
    AddSpotRequest,
    ReorderRequest,
    TrayResponse,
    UpdateTrayItemRequest,
)

# 트레이를 바꾸는 API 는 모두 같은 편집 함수를 거친다.
# 채팅의 담기 · 빼기 · 순서 도구(MCP)도 같은 함수를 쓴다
router = APIRouter(prefix="/api/plans/{plan_id}", tags=["트레이"])

NOT_MINE = err(
    "일정이 없거나 내 일정이 아님 — 남의 일정이 있다는 것도 알리지 않게 403 이 아니라 404"
)
WAITING_CARD = err("확인 카드 대기 중이거나 확정된 일정")


@router.post(
    "/tray",
    summary="[견본] 스팟 담기",
    response_model=TrayResponse,
    status_code=201,
    responses={
        **NOT_YET,
        400: err(f"이미 {MAX_SPOTS}곳을 담음"),
        404: NOT_MINE,
        409: err("이미 담긴 장소 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
async def add_spot(plan_id: UUID, body: AddSpotRequest) -> TrayResponse:
    """맨 뒤에 담는다. 날짜가 있으면 그 장소의 임시휴무 확인을 시작한다(결과는 실시간 알림으로).
    7곳째부터는 화면이 「권장 6곳」을 한 번 안내한다."""
    not_implemented()


@router.delete(
    "/tray/{place_id}",
    summary="[견본] 스팟 빼기",
    response_model=TrayResponse,
    responses={**NOT_YET, 404: err("일정 또는 그 장소가 트레이에 없음"), 409: WAITING_CARD},
)
async def remove_spot(plan_id: UUID, place_id: str) -> TrayResponse:
    """빼고 나서 뒤의 순서를 당긴다.
    앞 스팟의 직접 고른 이동수단은 다음 스팟이 바뀌었으니 지운다."""
    not_implemented()


@router.put(
    "/tray/order",
    summary="[견본] 순서 바꾸기",
    response_model=TrayResponse,
    responses={
        **NOT_YET,
        400: err("보낸 목록이 지금 트레이와 장소 구성이 다름"),
        404: NOT_MINE,
        409: err("tray_version 이 지금과 다름 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
async def reorder(plan_id: UUID, body: ReorderRequest) -> TrayResponse:
    """드래그 결과의 새 순서. 다음 스팟이 그대로인 구간은 직접 고른 이동수단을 유지하고,
    다음 스팟이 바뀐 구간만 자동으로 되돌린다."""
    not_implemented()


@router.patch(
    "/tray/{place_id}",
    summary="[견본] 체류시간 · 이동수단 바꾸기",
    response_model=TrayResponse,
    responses={**NOT_YET, 404: err("일정 또는 그 장소가 트레이에 없음"), 409: WAITING_CARD},
)
async def update_tray_item(
    plan_id: UUID, place_id: str, body: UpdateTrayItemRequest
) -> TrayResponse:
    """결과 화면 편집. 보낸 칸만 바꾸고, null 이면 기본 규칙으로 되돌린다.
    결과 단계면 일정을 다시 계산한다."""
    not_implemented()


@router.post(
    "/undo",
    summary="[견본] 되돌리기",
    response_model=TrayResponse,
    responses={
        **NOT_YET,
        404: NOT_MINE,
        409: err("되돌릴 편집이 없음 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
async def undo(plan_id: UUID) -> TrayResponse:
    """직전 편집 하나를 되돌린다. 채팅 요청 한 번으로 바뀐 편집은 한 묶음으로 되돌린다."""
    not_implemented()
