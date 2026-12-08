# 설계: notes/itinerary-sheet.md
"""여행 지역 — 팀이 정한 지역 단위. 행정구역과 무관하다
(하코네 · 가마쿠라는 같은 현이지만 여행자에게는 다른 지역).

표(`areas`)는 스팟 도메인 모델에 있다. 다른 도메인은 이 함수들로만 읽는다.
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domains.spots.models import Area as AreaRow
from tabidori_contracts.areas import Area


def list_areas(db: Session) -> list[Area]:
    # 번호 순 = 넣은 순서(오사카 · 교토). 받아 적기 안내 문구도 이 순서로 읽는다
    rows = db.scalars(select(AreaRow).order_by(AreaRow.area_id))
    return [Area(area_id=r.area_id, name=r.name_ko, lat=r.latitude, lng=r.longitude) for r in rows]


def get_area_names(
    # 요청이 끝날 때까지 붙잡지 않는다 — 받아 적기는 이 뒤에 Claude 를 몇 초 기다린다
    db: Annotated[Session, Depends(get_db, scope="function")],
) -> list[str]:
    """의존성. 테스트는 이것만 바꿔 끼워 DB 없이 받아 적기를 본다."""
    return [a.name for a in list_areas(db)]
