"""MCP 도구 11개. 화면 API 와 같은 서비스 함수를 감싼다
— 규칙(10곳 상한 · 확정 후 잠금 등)이 한 곳에만 있게.

그래프는 쿠키가 없어서 "누구의 일정인지"를 확인할 수 없다. 대신 /mcp 는 비밀 토큰이 맞아야만
열리고(endpoint.py), 일정은 그래프가 들고 있는 일정 ID(= 스레드 ID)로 찾는다.
"""

import datetime as dt
import uuid
from collections.abc import Callable
from typing import Annotated

import anyio
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field
from sqlalchemy.orm import Session

from app.core.db import get_engine
from app.core.errors import AppError, NotFound
from app.domains.areas import service as areas_service
from app.domains.plans import service as plans_service
from app.domains.plans.models import Plan
from app.domains.spots import service as spots_service
from app.domains.spots.clients import get_places_client, get_places_limit
from app.domains.tray import service as tray_service
from tabidori_contracts.areas import Area
from tabidori_contracts.mcp_tools import TOOLS
from tabidori_contracts.plans import PlanResponse
from tabidori_contracts.spots import (
    Category,
    CategoryCode,
    PlaceSearchResult,
    SpotDetail,
    SpotSummary,
    Tag,
)
from tabidori_contracts.tray import (
    AddSpotRequest,
    ReorderRequest,
    TrayResponse,
    UpdateTrayItemRequest,
)

server = MCPServer(
    name="tabidori",
    instructions="타비도리 웹서버의 도구. 일정은 plan_id(= 스레드 ID)로 가리킨다.",
)

READ = ToolAnnotations(readOnlyHint=True)
EDIT = ToolAnnotations(readOnlyHint=False, destructiveHint=False)
PlanId = Annotated[uuid.UUID, Field(description="일정 ID = 채팅 스레드 ID")]
PlaceId = Annotated[str, Field(min_length=1, description="Google 장소 ID")]


async def _run[T](work: Callable[[Session], T]) -> T:
    """DB 세션을 열고 서비스 함수를 돌린다.
    서비스 함수는 동기라서 다른 스레드에서 돌려 서버가 멈추지 않게 한다."""

    def in_thread() -> T:
        with Session(get_engine(), expire_on_commit=False) as db:
            return work(db)

    try:
        return await anyio.to_thread.run_sync(in_thread)
    except AppError as e:
        # 10곳 초과 · 이미 담김 같은 예상한 실패는 그래프(Claude)가 읽을 수 있게 그 문장 그대로
        raise ToolError(e.detail) from e


def _plan(db: Session, plan_id: uuid.UUID) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise NotFound("없는 일정이에요")
    return plan


# ── 읽기 ──
@server.tool(description=TOOLS["list_areas"], annotations=READ)
async def list_areas() -> list[Area]:
    return await _run(areas_service.list_areas)


@server.tool(description=TOOLS["list_tags"], annotations=READ)
async def list_tags() -> list[Tag]:
    return await _run(spots_service.list_tags)


@server.tool(description=TOOLS["list_categories"], annotations=READ)
async def list_categories() -> list[Category]:
    return spots_service.list_categories()


@server.tool(description=TOOLS["list_spots"], annotations=READ)
async def list_spots(
    area_id: int | None = None,
    category: CategoryCode | None = None,
    tag_ids: list[int] | None = None,
) -> list[SpotSummary]:
    return await _run(lambda db: spots_service.list_spots(db, area_id, category, tag_ids or []))


@server.tool(description=TOOLS["get_spot"], annotations=READ)
async def get_spot(place_id: PlaceId, date: dt.date | None = None) -> SpotDetail:
    return await _run(lambda db: spots_service.get_spot_detail(db, place_id, date))


@server.tool(description=TOOLS["search_places"], annotations=READ)
async def search_places(
    plan_id: PlanId,
    query: Annotated[str, Field(min_length=1, description="찾을 말")],
    area_id: Annotated[int | None, Field(description="주면 그 지역 근처를 먼저")] = None,
) -> list[PlaceSearchResult]:
    # 호출 상한은 화면 검색과 같은 것을 쓰되, 일정(= 대화) 하나를 한 사람으로 센다
    # — 그래프 전체를 한 사람으로 세면 여러 사람이 동시에 대화할 때 서로 막는다
    return await _run(
        lambda db: spots_service.search_places(
            db, get_places_client(), get_places_limit(), f"plan:{plan_id}", query, area_id
        )
    )


@server.tool(description=TOOLS["get_plan"], annotations=READ)
async def get_plan(plan_id: PlanId) -> PlanResponse:
    return await _run(lambda db: plans_service.to_response(db, _plan(db, plan_id)))


# ── 트레이 고치기 ──
@server.tool(description=TOOLS["add_to_tray"], annotations=EDIT)
async def add_to_tray(
    plan_id: PlanId,
    place_id: PlaceId,
    dwell_min: Annotated[int | None, Field(ge=10, le=600, description="체류시간(분)")] = None,
) -> TrayResponse:
    body = AddSpotRequest(place_id=place_id, dwell_min=dwell_min)
    return await _run(lambda db: tray_service.add_spot(db, _plan(db, plan_id), body))


@server.tool(description=TOOLS["remove_from_tray"], annotations=EDIT)
async def remove_from_tray(plan_id: PlanId, place_id: PlaceId) -> TrayResponse:
    return await _run(lambda db: tray_service.remove_spot(db, _plan(db, plan_id), place_id))


@server.tool(description=TOOLS["reorder_tray"], annotations=EDIT)
async def reorder_tray(plan_id: PlanId, order: ReorderRequest) -> TrayResponse:
    return await _run(lambda db: tray_service.reorder(db, _plan(db, plan_id), order))


@server.tool(description=TOOLS["update_tray_item"], annotations=EDIT)
async def update_tray_item(
    plan_id: PlanId, place_id: PlaceId, changes: UpdateTrayItemRequest
) -> TrayResponse:
    return await _run(
        lambda db: tray_service.update_item(db, _plan(db, plan_id), place_id, changes)
    )
