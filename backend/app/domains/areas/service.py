"""여행 지역 — 팀이 정한 지역 단위(행정구역과 무관, DB설계 2-11).

DB(`areas` 표)가 생기기 전까지 코드 상수로 둔다. 기능 개발은 오사카 · 교토 두 곳부터(11/23 현우).
DB로 옮겨도 다른 도메인은 이 함수만 부르므로 바뀌지 않는다.
"""

AREAS: tuple[str, ...] = ("오사카", "교토")


def list_area_names() -> list[str]:
    return list(AREAS)
