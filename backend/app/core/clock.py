from datetime import date, datetime
from zoneinfo import ZoneInfo


def get_today() -> date:
    """오늘 날짜. 서버 시계(UTC)로 하면 자정~오전 9시에 하루 어긋난다.

    사용자는 한국에서 계획하고 여행지는 일본이다 — 둘 다 UTC+9 라 날짜가 같다.
    """
    return datetime.now(ZoneInfo("Asia/Seoul")).date()
