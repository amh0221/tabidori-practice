"""대화가 읽는 일정 — 주인 확인을 거친 일정에서 지역 · 날짜 · 이동수단만 꺼낸다."""

import datetime as dt
from dataclasses import dataclass, field
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.anon_session import read_anon_id
from app.core.db import get_db
from app.core.errors import NotFound
from app.core.login_session import read_user_id
from app.domains.chat import dev_data
from app.domains.plans import service as plans_service
from app.domains.spots import service as spots_service
from app.domains.spots.models import Area
from app.domains.tray import service as tray_service
from tabidori_contracts.common import TravelMode
from tabidori_contracts.graph import SpotCandidate, TraySpot
from tabidori_contracts.ui_parts import SpotView


@dataclass(frozen=True)
class PlanForChat:
    plan_id: UUID
    area: str
    date: dt.date | None
    modes: list[TravelMode]
    # 지금 담긴 순서. 답장마다 Claude 에게 그대로 준다 — 대화 기록에서 거슬러 추론하게 두지 않는다
    tray: list[TraySpot] = field(default_factory=list)


def get_chat_plan(
    plan_id: UUID,
    request: Request,
    # 스트림이 끝날 때까지 DB 연결을 붙잡지 않는다 — 대화는 몇 분씩 열려 있다
    db: Annotated[Session, Depends(get_db, scope="function")],
) -> PlanForChat:
    """주인이 아니면 404(남의 일정이 있다는 것도 알리지 않는다). 테스트는 이것을 바꿔 끼운다."""
    plan = plans_service.get_owned(db, plan_id, read_anon_id(request), read_user_id(request))
    # 지역은 만들 때 필수지만, 지역 행이 지워지면 비어 있을 수 있다(ON DELETE SET NULL)
    area = db.get(Area, plan.filter_area_id) if plan.filter_area_id is not None else None
    if area is None:
        raise NotFound("여행 지역이 없는 일정이에요")
    tray = tray_service.get_tray(db, plan)
    return PlanForChat(
        plan_id=plan.plan_id,
        area=area.name_ko,
        date=plan.date,
        modes=list(plan.allowed_modes),  # type: ignore[arg-type]
        tray=[TraySpot(id=i.place_id, name=i.name) for i in tray.items],
    )


Candidates = tuple[list[SpotCandidate], dict[str, SpotView]]


def get_candidates(
    plan: Annotated[PlanForChat, Depends(get_chat_plan)],
    db: Annotated[Session, Depends(get_db, scope="function")],
) -> Candidates:
    """Claude 에게 줄 후보와 화면에 넣을 스팟 정보.

    이름을 장소 이름 표에 남겨 트레이가 찾게 한다.
    """
    candidates, views = dev_data.load_candidates(plan.area)
    spots_service.remember_labels(db, [(i, v.name, v.name_ja) for i, v in views.items()])
    return candidates, views
