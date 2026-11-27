"""스팟 찾기. 카테고리는 고정값이라 DB 를 만들기 전까지 여기에 둔다."""

from tabidori_contracts.spots import Category

CATEGORIES = [
    Category(code="sight", name_ko="관광지"),
    Category(code="activity", name_ko="액티비티"),
    Category(code="shopping", name_ko="쇼핑"),
    Category(code="restaurant", name_ko="맛집"),
    Category(code="cafe", name_ko="카페"),
    Category(code="etc", name_ko="기타"),
]


def list_categories() -> list[Category]:
    return CATEGORIES
