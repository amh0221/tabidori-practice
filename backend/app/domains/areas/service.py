# 설계: notes/itinerary-sheet.md
"""여행 지역 — 팀이 정한 지역 단위. 행정구역과 무관하다
(하코네 · 가마쿠라는 같은 현이지만 여행자에게는 다른 지역).

DB(`areas` 표)가 생기기 전까지 코드 상수로 둔다. 기능 개발은 오사카 · 교토 두 곳부터(11/23 현우).
DB로 옮겨도 다른 도메인은 이 함수들만 부르므로 바뀌지 않는다.
표를 만들 때 착지 중심 좌표(lat · lng) 칸이 필요하다 — 지금 테이블 명세에는 없다.
"""

from tabidori_contracts.areas import Area

AREAS: tuple[Area, ...] = (
    Area(name="오사카", lat=34.6873, lng=135.5259),  # 오사카성 천수각
    Area(name="교토", lat=35.0035, lng=135.768),  # 시조 가와라마치 부근
)


def list_areas() -> list[Area]:
    return list(AREAS)


def list_area_names() -> list[str]:
    return [a.name for a in AREAS]
