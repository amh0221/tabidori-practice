from collections.abc import AsyncIterable
from datetime import date
from functools import cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse

from app.core.clock import get_today
from app.core.config import settings
from app.core.stub import NOT_YET, not_implemented
from app.domains.chat import dev_data
from app.domains.chat.gateway import AgentGateway
from app.domains.chat.relay import REPLY_FAILED, relay
from tabidori_contracts.chat import ChatEvent, SendMessageRequest, StartChatRequest
from tabidori_contracts.graph import FirstViewInput
from tabidori_contracts.ui_parts import Facts, SurfaceData

router = APIRouter(prefix="/api/plans/{plan_id}/chat", tags=["채팅 · 생성형 UI"])


def json_err(description: str) -> dict:
    """오류는 스트림이 아니라 JSON 이다.

    err() 를 쓰면 이 경로의 응답 종류(text/event-stream)로 적혀 명세가 틀린다.
    """
    schema = {"$ref": "#/components/schemas/ErrorResponse"}
    return {"description": description, "content": {"application/json": {"schema": schema}}}


@cache
def get_gateway() -> AgentGateway:
    # SDK 클라이언트 안에 연결 풀이 있다 — 요청마다 만들지 않는다
    return AgentGateway(settings.agent_url)


async def claim_plan(
    plan_id: UUID,
    body: StartChatRequest,
    gateway: Annotated[AgentGateway, Depends(get_gateway)],
) -> dev_data.PlanForChat:
    """스트림을 열기 전에 거른다. 스트림이 시작되면 상태 코드를 바꿀 수 없다.

    body 를 여기서도 받는 이유: 받아 두면 바디가 틀렸을 때(422) 이 함수가 아예 불리지 않는다.
    안 받으면 스레드부터 만들고 422 가 나서, 그 일정은 다시 시작할 수 없게 된다.
    """
    plan = dev_data.load_plan(plan_id)
    if plan is None:
        raise HTTPException(404, "일정이 없어요")
    if not await gateway.claim_thread(plan_id):
        raise HTTPException(409, "이미 시작한 일정이에요")
    return plan


@router.post(
    "/start",
    summary="대화 시작(착지)",
    response_class=EventSourceResponse,
    # 빈 칸(null)을 보내지 않는다 — A2UI 는 칸이 없는 것과 null 을 다르게 본다
    response_model_exclude_none=True,
    responses={404: json_err("일정이 없거나 내 일정이 아님"), 409: json_err("이미 시작한 일정")},
)
async def start(
    body: StartChatRequest,
    plan: Annotated[dev_data.PlanForChat, Depends(claim_plan)],
    gateway: Annotated[AgentGateway, Depends(get_gateway)],
    today: Annotated[date, Depends(get_today)],
) -> AsyncIterable[ChatEvent]:
    """착지 때 한 번. 일정표 값으로 에이전트를 시작하고 첫 화면 부품을 스트림으로 돌려준다.

    조각은 `data:` 에 JSON 하나씩, `type` 으로 갈린다 — a2ui · say · error · end.
    """
    candidates, views = dev_data.load_candidates(plan.area)
    facts = Facts()  # 날짜가 생기면 휴무 · 날씨를 채운다(검증 엔진 · Loop A)
    start_input = FirstViewInput(
        area=plan.area,
        date=plan.date,
        today=today,
        modes=plan.modes,
        wish=body.wish,
        spots=candidates,
        facts=facts,
    )
    async for event in relay(
        gateway.first_view(plan.plan_id, start_input),
        SurfaceData(spots=views, facts=facts),
        basis=plan.date or today,
        on_failure=lambda: gateway.release_thread(plan.plan_id),
    ):
        yield event


async def ready_thread(
    plan_id: UUID,
    body: SendMessageRequest,
    gateway: Annotated[AgentGateway, Depends(get_gateway)],
) -> dev_data.PlanForChat:
    """스트림을 열기 전에 거른다. body 를 받는 이유는 claim_plan 과 같다(바디가 틀리면 422 가 먼저).

    실행 중이면 플랫폼도 거절(reject)하지만, 그때는 이미 스트림이 열려 상태 코드를 바꿀 수 없다.
    """
    plan = dev_data.load_plan(plan_id)
    if plan is None:
        raise HTTPException(404, "일정이 없어요")
    status = await gateway.thread_status(plan_id)
    if status is None:
        raise HTTPException(404, "아직 대화를 시작하지 않은 일정이에요")
    # interrupted = 확인 카드에 답을 기다리는 중. 그동안 새 말이 들어가면 카드가 조용히 사라진다
    if status in ("busy", "interrupted"):
        raise HTTPException(409, "타비도리가 아직 답하는 중이에요")
    return plan


@router.post(
    "",
    summary="답장 보내기",
    response_class=EventSourceResponse,
    response_model_exclude_none=True,
    responses={
        404: json_err("일정이 없거나 아직 착지 전"),
        409: json_err("타비도리가 답하는 중 · 확인 카드 대기 중"),
    },
)
async def send_message(
    body: SendMessageRequest,
    plan: Annotated[dev_data.PlanForChat, Depends(ready_thread)],
    gateway: Annotated[AgentGateway, Depends(get_gateway)],
    today: Annotated[date, Depends(get_today)],
) -> AsyncIterable[ChatEvent]:
    """타비도리에게 답장한다. 말과 다시 짠 화면 부품을 스트림으로 돌려준다(조각 모양은 착지와 같다).

    화면을 다시 짜면 새 화면이 오고, 말로만 답하면 화면 조각 없이 말만 온다.
    """
    _, views = dev_data.load_candidates(plan.area)
    # 실패해도 스레드는 지우지 않는다 — 착지와 달리 지우면 대화 전체가 사라진다
    async for event in relay(
        gateway.reply(plan.plan_id, body.text),
        SurfaceData(spots=views, facts=Facts()),
        basis=plan.date or today,
        failed=REPLY_FAILED,
    ):
        yield event


@router.post("/answer", summary="[구현 전] 화면 부품에서 누른 것 보내기", responses=NOT_YET)
async def answer(plan_id: UUID) -> None:
    """확인 카드의 「이 곳이 맞나요?」 답, 칩 고르기, 달력 날짜 등.
    멈춰 있던 에이전트를 이어서 실행한다.

    **미정:** 생성형 UI 부품의 이벤트 모양을 정하면서 바뀔 수 있다.
    """
    not_implemented()


@router.post("/stop", summary="[구현 전] 멈춤", responses=NOT_YET)
async def stop(plan_id: UUID) -> None:
    """실행 중인 에이전트를 취소한다(Claude 비용 절약). 이미 트레이에 쓴 것은 되돌리지 않는다."""
    not_implemented()
