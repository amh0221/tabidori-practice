import json
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.db import DbSession
from app.core.stub import err
from app.domains.me.deps import LoggedInUser
from app.domains.plans import service as plans_service
from app.domains.plans.deps import OwnedPlan
from app.domains.spots.clients import PlacesClient, get_places_client
from app.domains.verify import service
from app.domains.verify.clients import TravelClients, get_travel_clients
from tabidori_contracts.verify import ConfirmResponse, VerifyResult

router = APIRouter(prefix="/api/plans/{plan_id}", tags=["검증 · 확정"])

Travel = Annotated[TravelClients, Depends(get_travel_clients)]
Places = Annotated[PlacesClient, Depends(get_places_client)]
NOT_MINE = err("일정이 없거나 내 일정이 아님")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post(
    "/verify",
    summary="검증하기",
    responses={
        200: {"description": "progress · end 이벤트 스트림", "content": {"text/event-stream": {}}},
        400: err("트레이가 비었거나 날짜가 없음"),
        404: NOT_MINE,
        409: err("이미 검증 중 · 확인 카드 대기 중 · 확정된 일정"),
    },
)
def verify(plan: OwnedPlan, db: DbSession, travel: Travel, places: Places) -> StreamingResponse:
    """이동시간 · 영업시간 · 날씨를 모아 방문 순서를 계산한다.
    진행 체크리스트를 스트림(SSE)으로 보내고, 끝나면 결과는 GET /result 로 받는다.
    두 탭이 동시에 눌러도 한쪽만 시작한다."""
    plans_service.begin_verifying(db, plan)
    try:
        res = service.compute(db, plan, travel, places)
        service.save(db, res)
        mine = res.patterns[0]
        plans_service.finish_verifying(
            db,
            plan,
            res.tray_version,
            [v.model_dump() for v in mine.violations],
            res.bottleneck is not None,
        )
    except Exception:
        plans_service.fail_verifying(db, plan)
        raise
    steps = [
        f"트레이 {len(mine.stops)}곳을 불러왔어요",
        "영업시간 · 휴관일을 확인했어요",
        f"이동시간을 계산했어요(총 {mine.total_move_min}분)",
        "날씨를 확인했어요",
        f"다른 순서 {len(res.patterns) - 1}개와 비교했어요",
    ]

    def stream() -> Iterator[str]:
        for i, label in enumerate(steps, start=1):
            yield _sse("progress", {"step": i, "total": len(steps), "label": label})
        yield _sse("end", {"violation_count": len(mine.violations)})

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.get(
    "/result",
    summary="검증 결과",
    response_model=VerifyResult,
    responses={404: NOT_MINE, 409: err("아직 검증하지 않음 · 검증 뒤 트레이가 바뀜")},
)
def get_result(plan: OwnedPlan, db: DbSession, travel: Travel, places: Places) -> VerifyResult:
    """패턴(mine · A · B), 구간별 이동시간 · 도착 시각, 위반 목록, 병목.
    이동시간은 30분만 보관(약관)하므로 지나면 같은 트레이로 다시 계산한다."""
    return service.result(db, plan, travel, places)


@router.post(
    "/confirm",
    summary="확정하기",
    response_model=ConfirmResponse,
    responses={
        401: err("로그인 필요"),
        404: NOT_MINE,
        409: err("검증 전 · 검증 뒤 트레이가 바뀜 · 이미 확정됨"),
    },
)
def confirm(plan: OwnedPlan, user: LoggedInUser, db: DbSession) -> ConfirmResponse:
    """로그인이 필요하다. 익명 일정을 계정으로 옮기고 확정한다.
    위반이 남아 있으면 감수한 채로 확정한다.
    [수정하기]로 만든 초안이면 옛 확정본을 지운다. Google 캘린더에 넣는 링크를 함께 준다."""
    res = service.cached(db, plan.plan_id)
    confirmed = plans_service.confirm(db, plan, user.user_id)
    return ConfirmResponse(
        plan=plans_service.to_response(db, confirmed),
        calendar_url=service.calendar_url(confirmed, res),
    )
