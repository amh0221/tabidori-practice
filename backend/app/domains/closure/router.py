import asyncio
import datetime as dt
import json
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import DbSession, get_engine
from app.core.errors import BadRequest, TooManyRequests
from app.core.stub import err
from app.domains.closure import service
from app.domains.plans.deps import OwnedPlan
from app.domains.tray import service as tray_service
from tabidori_contracts.closure import ClosureCheck
from tabidori_contracts.loop_a import RecheckItem, RecheckRequest, RecheckResponse

router = APIRouter(prefix="/api/plans/{plan_id}", tags=["임시휴무 확인"])


@router.post(
    "/recheck",
    summary="임시휴무 다시 확인",
    response_model=RecheckResponse,
    status_code=202,
    responses={
        400: err("일정에 날짜가 없음 — 그날의 공지를 확인하므로 날짜가 필요"),
        404: err("일정이 없거나 내 일정이 아님"),
        429: err("이 일정의 확인 횟수(30회)를 다 씀"),
    },
)
def recheck(plan: OwnedPlan, body: RecheckRequest, db: DbSession) -> RecheckResponse:
    """[지금 확인]. 24시간 재사용을 건너뛰고 다시 확인한다. 같은 장소 · 날짜를 누가 이미 확인 중이면
    새로 시작하지 않고 그 확인에 합류한다.
    확인은 수십 초 걸려서 바로 202 로 답하고 결과는 실시간 알림으로 보낸다."""
    if plan.date is None:
        raise BadRequest("여행 날짜를 먼저 정해 주세요")
    in_tray = [r.place_id for r in tray_service.rows(db, plan.plan_id)]
    targets = [p for p in (body.place_ids or in_tray) if p in in_tray]
    checks, started = service.start_checks(db, targets, plan.date, force=True)
    if plan.loop_a_count + started > service.MAX_CHECKS_PER_PLAN:
        db.rollback()
        raise TooManyRequests("이 일정의 확인 횟수(30회)를 다 썼어요")
    plan.loop_a_count += started
    db.commit()
    return RecheckResponse(
        items=[RecheckItem(place_id=p, closure=c) for p, c in checks.items()],
        remaining=service.MAX_CHECKS_PER_PLAN - plan.loop_a_count,
    )


@router.get(
    "/events",
    summary="실시간 알림 (SSE)",
    responses={
        200: {"description": "badge · end 이벤트 스트림", "content": {"text/event-stream": {}}},
        404: err("일정이 없거나 내 일정이 아님"),
    },
)
def events(plan: OwnedPlan) -> StreamingResponse:
    """이 일정의 배지 바뀜을 서버가 계속 보내는 스트림(Server-Sent Events).
    처음 연결하면 지금 상태를 한 번 보내고, 바뀐 장소만 다시 보낸다.
    이벤트: badge(장소 하나의 확인 상태) · end(연결을 닫음 — 화면이 다시 연결한다)."""
    plan_id, date = plan.plan_id, plan.date

    async def stream() -> AsyncIterator[str]:
        sent: dict[str, str] = {}
        deadline = time.monotonic() + settings.events_max_seconds
        while True:
            # DB 조회만 잠깐 스레드에서 — 기다리는 동안은 스레드를 붙잡지 않는다
            closures = await asyncio.to_thread(_load, plan_id, date)
            for place_id, check in closures.items():
                data = check.model_dump_json()
                if sent.get(place_id) != data:
                    sent[place_id] = data
                    payload = json.dumps({"place_id": place_id, "closure": json.loads(data)})
                    yield f"event: badge\ndata: {payload}\n\n"
            if time.monotonic() >= deadline:
                yield "event: end\ndata: {}\n\n"
                return
            await asyncio.sleep(settings.events_poll_seconds)

    return StreamingResponse(stream(), media_type="text/event-stream")


def _load(plan_id: uuid.UUID, date: dt.date | None) -> dict[str, ClosureCheck]:
    # 요청의 세션은 응답이 시작되면 닫히므로 여기서 따로 연다
    with Session(get_engine()) as db:
        ids = [r.place_id for r in tray_service.rows(db, plan_id)]
        return service.get_closures(db, ids, date)
