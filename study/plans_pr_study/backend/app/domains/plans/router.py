# [공부용] 이 파일은 팀에 올리지 않아요. 올릴 땐 plans_pr.zip의 파일을 쓰세요.
# 바뀐 곳은 import와 맨 위 두 창구(create_plan, get_plan)뿐이에요.

from uuid import UUID  # 일정 번호 타입

from fastapi import APIRouter  # 창구 묶음 틀

from app.core.stub import NOT_YET, err, not_implemented  # 팀이 만든 [구현 전] 도구 (아래 설명)
# NOT_YET: 명세에 "501 아직 구현 전" 줄을 넣음
# err("설명"): 명세에 오류 한 줄(ErrorResponse 모양)을 넣음
# not_implemented(): 부르면 501을 돌려줌
from tabidori_contracts.plans import (  # 일정 모양들 (CreatePlanRequest, PlanResponse를 이번에 추가로 가져옴)
    CreatePlanRequest,
    PlanFilters,
    PlanResponse,
    UpdateFiltersRequest,
)

router = APIRouter(prefix="/api/plans", tags=["일정"])  # 모든 주소 앞에 /api/plans, /docs에선 "일정" 묶음


@router.post(  # POST /api/plans
    "",  # prefix 뒤에 붙는 게 없음 → /api/plans 그대로
    summary="[견본] 일정 만들기",  # [구현 전] → [견본]: 모양은 다 채웠고 동작은 아직 501
    response_model=PlanResponse,  # 응답 모양 = PlanResponse (프론트 타입이 이걸로 생김)
    status_code=201,  # 새로 만들었으니 201
    responses=NOT_YET,  # 아직 501이라 NOT_YET은 남겨 둠 ([견본]과 같이 움직여야 테스트 통과)
)
async def create_plan(body: CreatePlanRequest) -> PlanResponse:  # 요청 Body를 함수 인자로 받음
    """착지할 때 일정을 만든다.
    시작 화면에서 적은 지역 · 날짜 · 이동수단을 저장하고 일정 ID를 돌려준다.
    일정 ID = 채팅 스레드 ID.

    시작 화면을 건너뛰어도 빈 값으로 만든다(모든 칸이 선택).
    """
    not_implemented()  # 아직 동작 없음 → 501 (2차 PR에서 service 호출로 바꿈)


@router.get(  # GET /api/plans/{plan_id}
    "/{plan_id}",
    summary="[견본] 일정 불러오기",  # [구현 전] → [견본]
    response_model=PlanResponse,  # 응답 모양 = PlanResponse
    responses={**NOT_YET, 404: err("일정이 없거나 내 일정이 아님")},  # 501 줄 + 404 오류 줄
)
async def get_plan(plan_id: UUID) -> PlanResponse:  # 주소의 {plan_id}를 UUID로 받음 (형식 틀리면 422)
    """필터 · 트레이 · 단계(편집 · 검증 중 · 결과 · 확정)
    · 마지막 검증 요약. 다시 열었을 때 화면 복원용."""
    not_implemented()  # 아직 501


# ── 아래 창구들(필터 바꾸기 · 초안 삭제 · 수정하기)은 develop 그대로라 생략 ──
