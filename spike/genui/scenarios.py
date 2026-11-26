"""스파이크용 가짜 데이터와 세 입력. 스팟 정보 · 휴무 · 날씨는 실제가 아니다(모양만 맞춘 가짜)."""

# 서버(코드)가 아는 것 — Claude 가 지어내면 안 되는 값
SPOTS: dict[str, dict] = {
    "tofukuji": {"name": "도후쿠지", "name_ja": "東福寺", "tags": ["단풍", "절"], "indoor": False},
    "eikando": {
        "name": "에이칸도",
        "name_ja": "永観堂",
        "tags": ["단풍", "야경", "절"],
        "indoor": False,
    },
    "nanzenji": {
        "name": "난젠지",
        "name_ja": "南禅寺",
        "tags": ["단풍", "절", "산책"],
        "indoor": False,
    },
    "kiyomizu": {
        "name": "기요미즈데라",
        "name_ja": "清水寺",
        "tags": ["절", "전망"],
        "indoor": False,
    },
    "ippodo": {
        "name": "잇포도 차호",
        "name_ja": "一保堂茶舗",
        "tags": ["말차", "카페"],
        "indoor": True,
    },
    "museum": {
        "name": "교토 국립박물관",
        "name_ja": "京都国立博物館",
        "tags": ["박물관"],
        "indoor": True,
    },
}

# 날짜가 있을 때 코드가 계산해 두는 사실(가짜). 화면 카드에는 이 값이 그대로 들어간다
FACTS_BY_DATE: dict[str, dict] = {
    "2026-11-29": {
        "closed": ["ippodo"],  # 그날 휴무
        "weather": "rain",  # 비 예보
    }
}

SCENARIOS: list[dict] = [
    {
        "key": "no-date",
        "title": "교토 · 단풍 · 날짜 없음",
        "trip": {
            "area": "교토",
            "date": None,
            "modes": ["walk", "transit"],
            "wish": "단풍이랑 말차",
        },
    },
    {
        "key": "date-rain",
        "title": "교토 · 11/29(비) · 단풍",
        "trip": {"area": "교토", "date": "2026-11-29", "modes": ["walk"], "wish": "단풍이랑 말차"},
    },
    {
        "key": "area-only",
        "title": "교토만",
        "trip": {"area": "교토", "date": None, "modes": [], "wish": None},
    },
]


def context_for(trip: dict) -> dict:
    """Claude 에게 주는 상황. 스팟은 id · 이름 · 태그만, 사실은 코드가 계산한 것만."""
    facts = FACTS_BY_DATE.get(trip["date"] or "", {})
    return {
        "trip": trip,
        "spots": [
            {"id": k, "name": v["name"], "tags": v["tags"], "indoor": v["indoor"]}
            for k, v in SPOTS.items()
        ],
        "facts": {
            "closed_on_date": facts.get("closed", []),
            "weather_on_date": facts.get("weather"),
        },
    }
