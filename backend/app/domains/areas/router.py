# 설계: notes/itinerary-sheet.md
from fastapi import APIRouter

from app.domains.areas.service import list_areas
from tabidori_contracts.areas import Area

router = APIRouter(prefix="/api", tags=["areas"])


@router.get("/areas", response_model=list[Area])
async def get_areas() -> list[Area]:
    return list_areas()
