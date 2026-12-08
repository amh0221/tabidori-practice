# 설계: notes/itinerary-sheet.md
"""여행 지역 — 일정표의 "어디로" 칸이 고르는 목록."""

from pydantic import BaseModel, Field


class Area(BaseModel):
    area_id: int = Field(description="일정을 만들 때(POST /api/plans) 보내는 번호")
    name: str = Field(description="화면에 보이는 이름. 한 줄 받아 적기도 이 이름으로 채운다")
    # 종이새가 내려앉는 곳(지역 중심). 카메라 높이 · 기울기는 화면이 정한다
    lat: float
    lng: float
