import logging
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.db import DbSession
from app.core.errors import AppError, Unavailable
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
log = logging.getLogger(__name__)


@router.post(
    "/verify",
    summary="검증하기",
    response_model=VerifyResult,
    responses={
        400: err("트레이가 비었거나 날짜가 없음"),
        404: NOT_MINE,
        409: err("이미 검증 중 · 확인 카드 대기 중 · 확정된 일정"),
        503: err("계산 중 예상하지 못한 오류 — 잠시 뒤 다시"),
    },
)
def verify(plan: OwnedPlan, db: DbSession, travel: Travel, places: Places) -> VerifyResult:
    """영업시간 · 이동시간 · 날씨를 모아 내 순서를 판정하고, 제약을 다 지키는 대안 순서를 찾는다.
    결과를 바로 돌려준다(진행 연출은 화면이 한다). 같은 결과를 30분 동안 GET /result 로도 받는다.
    두 탭이 동시에 눌러도 한쪽만 시작한다."""
    plans_service.begin_verifying(db, plan)
    try:
        res = service.compute(db, plan, travel, places)
        service.save(db, res)
        plans_service.finish_verifying(
            db,
            plan,
            res.tray_version,
            [v.model_dump() for v in res.patterns[0].violations],
            res.has_bottleneck,
        )
    except AppError:
        plans_service.fail_verifying(db, plan)
        raise
    except Exception as e:
        # 처리 안 된 500 은 브라우저에 CORS 오류로만 보인다 — 503 으로 알린다
        log.exception("검증 계산 실패: %s", plan.plan_id)
        plans_service.fail_verifying(db, plan)
        raise Unavailable("검증을 지금 할 수 없어요 — 잠시 뒤 다시 해 주세요") from e
    return res


@router.get(
    "/result",
    summary="검증 결과",
    response_model=VerifyResult,
    responses={404: NOT_MINE, 409: err("아직 검증하지 않음 · 검증 뒤 트레이가 바뀜")},
)
def get_result(plan: OwnedPlan, db: DbSession, travel: Travel, places: Places) -> VerifyResult:
    """패턴(mine · fastest · roomiest), 구간별 이동시간 · 도착 시각, 위반 목록, 병목.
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
