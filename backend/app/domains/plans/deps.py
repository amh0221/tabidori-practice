"""일정 주인 확인. 일정을 다루는 API 는 모두 이 의존성을 건다(채팅 · 첫 화면 부품 포함).

    async def start_chat(plan_id: UUID = Depends(get_owned_plan)): ...

주인이 아니면 404 — 남의 일정이 있다는 사실도 알리지 않는다.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from app.core.anon_session import read_anon_id
from app.core.db import DbSession
from app.core.login_session import read_user_id
from app.domains.plans import service
from app.domains.plans.models import Plan


def get_owned_plan_row(plan_id: UUID, request: Request, db: DbSession) -> Plan:
    return service.get_owned(db, plan_id, read_anon_id(request), read_user_id(request))


OwnedPlan = Annotated[Plan, Depends(get_owned_plan_row)]


def get_owned_plan(plan: OwnedPlan) -> UUID:
    return plan.plan_id
