"""개발용 후보 스팟. 타비도리가 장소를 직접 찾게 되면(feat/place-search) 이 파일을 지운다.

지금은 어느 지역이든 교토 후보를 준다.
"""

from tabidori_contracts.graph import SpotCandidate
from tabidori_contracts.ui_parts import SpotView

# 좌표는 지도 확인용 근사값(소수 넷째 자리)
_KYOTO: list[tuple[str, str, str, list[str], bool, float, float]] = [
    ("tofukuji", "도후쿠지", "東福寺", ["단풍", "절"], False, 34.9762, 135.7740),
    ("eikando", "에이칸도", "永観堂", ["단풍", "야경", "절"], False, 35.0145, 135.7943),
    ("nanzenji", "난젠지", "南禅寺", ["단풍", "절", "산책"], False, 35.0113, 135.7942),
    ("kiyomizu", "기요미즈데라", "清水寺", ["절", "전망"], False, 34.9949, 135.7850),
    ("ippodo", "잇포도 차호", "一保堂茶舗", ["말차", "카페"], True, 35.0145, 135.7675),
    ("museum", "교토 국립박물관", "京都国立博物館", ["박물관"], True, 34.9900, 135.7731),
]


def load_candidates(area: str) -> tuple[list[SpotCandidate], dict[str, SpotView]]:
    """Claude 에게 줄 후보와, 화면 데이터 모델에 넣을 스팟 정보."""
    candidates = [
        SpotCandidate(id=i, name=n, tags=t, indoor=indoor) for i, n, _, t, indoor, _, _ in _KYOTO
    ]
    views = {
        i: SpotView(name=n, name_ja=ja, indoor=indoor, lat=lat, lng=lng)
        for i, n, ja, _, indoor, lat, lng in _KYOTO
    }
    return candidates, views
