"""돈이 드는 외부 API 를 지키는 호출 제한. 서버 한 대(EC2)라 메모리에 센다 — 재시작하면 0 부터."""

import datetime as dt
import threading
import time
from collections import defaultdict, deque

from app.core.errors import TooManyRequests

# 하루 상한은 한국 날짜로 센다(서버가 UTC 여도 한국 자정에 초기화).
# tzdata 가 없는 Windows 에서도 되게 고정 오프셋을 쓴다
KST = dt.timezone(dt.timedelta(hours=9))


def _today() -> dt.date:
    return dt.datetime.now(KST).date()


class RateLimit:
    def __init__(self, per_minute: int, per_day: int) -> None:
        self.per_minute = per_minute  # 한 사람(IP)당 1분에
        self.per_day = per_day  # 서버 전체 하루에
        self._lock = threading.Lock()
        self._recent: dict[str, deque[float]] = defaultdict(deque)
        self._day = _today()
        self._today = 0

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            if _today() != self._day:
                self._day, self._today = _today(), 0
            recent = self._recent[key]
            while recent and now - recent[0] > 60:
                recent.popleft()
            if len(recent) >= self.per_minute:
                raise TooManyRequests("검색이 너무 잦아요 — 잠시 뒤 다시 해 주세요")
            if self._today >= self.per_day:
                raise TooManyRequests("오늘 장소 검색 한도를 다 썼어요 — 내일 다시 해 주세요")
            recent.append(now)
            self._today += 1
