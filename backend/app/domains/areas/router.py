# 설계: notes/itinerary-sheet.md
from fastapi import APIRouter

from app.core.db import DbSession
from app.domains.areas.service import list_areas
from tabidori_contracts.areas import Area

router = APIRouter(prefix="/api", tags=["areas"])


@router.get("/areas", response_model=list[Area])
def get_areas(db: DbSession) -> list[Area]:
    return list_areas(db)
