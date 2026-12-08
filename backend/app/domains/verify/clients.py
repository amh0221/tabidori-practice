"""검증에 쓰는 외부 API: Google Routes(도보 · 자동차) · NAVITIME(전철) · Open-Meteo(날씨).

키가 없거나 꺼져 있거나 호출이 실패하면 직선거리 어림값을 쓴다 — 검증이 멈추지 않게.
테스트에서는 get_travel_clients 를 가짜로 바꾼다.
"""

import datetime as dt
import logging
from dataclasses import dataclass

import httpx

from app.core.clock import get_today
from app.core.config import settings
from app.domains.verify.engine import Place

log = logging.getLogger(__name__)
RAIN_PROBABILITY = 70  # 비 올 확률이 이 값(%) 이상이면 비 오는 날로 본다(설계 결정)


class _DailyCount:
    """NAVITIME 하루 호출 수(무료 플랜 보호). 한국 날짜가 바뀌면 0 부터."""

    def __init__(self) -> None:
        self.day: dt.date | None = None
        self.calls = 0

    def take(self, limit: int) -> bool:
        today = get_today()
        if self.day != today:
            self.day, self.calls = today, 0
        if self.calls >= limit:
            return False
        self.calls += 1
        return True


_navitime_today = _DailyCount()


class RoutesClient:
    URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
    MODES = {"walk": "WALK", "car": "DRIVE"}

    def __init__(self, api_key: str, enabled: bool) -> None:
        self.api_key, self.enabled = api_key, enabled and bool(api_key)

    def minutes(self, a: Place, b: Place, mode: str) -> int | None:
        if not self.enabled or mode not in self.MODES or None in (a.latitude, b.latitude):
            return None
        res = httpx.post(
            self.URL,
            headers={"X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": "routes.duration"},
            json={
                "origin": {"location": {"latLng": _latlng(a)}},
                "destination": {"location": {"latLng": _latlng(b)}},
                "travelMode": self.MODES[mode],
            },
            timeout=10,
        )
        res.raise_for_status()
        routes = res.json().get("routes") or []
        if not routes:
            return None
        return max(1, round(int(routes[0]["duration"].rstrip("s")) / 60))


class NavitimeClient:
    URL = "https://navitime-route-totalnavi.p.rapidapi.com/route_transit"
    HOST = "navitime-route-totalnavi.p.rapidapi.com"

    def __init__(self, api_key: str, enabled: bool, max_calls: int) -> None:
        self.api_key, self.enabled, self.max_calls = api_key, enabled and bool(api_key), max_calls

    def minutes(self, a: Place, b: Place, start: dt.datetime) -> int | None:
        """start = 그 구간을 실제로 출발하는 시각(앞 스팟을 떠나는 시각)."""
        if not self.enabled or None in (a.latitude, b.latitude):
            return None
        if not _navitime_today.take(self.max_calls):
            return None
        # 이용규약상 결과를 파일 · DB 에 캐싱하지 않는다(메모리에서만 쓰고 버림)
        res = httpx.get(
            self.URL,
            headers={"x-rapidapi-key": self.api_key, "x-rapidapi-host": self.HOST},
            params={
                "start": f"{a.latitude},{a.longitude}",
                "goal": f"{b.latitude},{b.longitude}",
                "start_time": start.strftime("%Y-%m-%dT%H:%M:%S"),
                "limit": 1,
            },
            timeout=15,
        )
        res.raise_for_status()
        items = res.json().get("items") or []
        if not items:
            return None
        return int(items[0]["summary"]["move"]["time"])


class WeatherClient:
    def __init__(self, url: str) -> None:
        self.url = url

    def rain_likely(self, lat: float, lng: float, date: dt.date) -> bool:
        # 예보는 16일 앞까지만 있다
        if not 0 <= (date - get_today()).days <= 15:
            return False
        res = httpx.get(
            self.url,
            params={
                "latitude": lat,
                "longitude": lng,
                "daily": "precipitation_probability_max",
                "timezone": "Asia/Tokyo",
                "start_date": date.isoformat(),
                "end_date": date.isoformat(),
            },
            timeout=10,
        )
        res.raise_for_status()
        probs = res.json().get("daily", {}).get("precipitation_probability_max") or [0]
        return (probs[0] or 0) >= RAIN_PROBABILITY


def _latlng(p: Place) -> dict[str, float]:
    return {"latitude": p.latitude, "longitude": p.longitude}  # type: ignore[dict-item]


@dataclass
class TravelClients:
    routes: RoutesClient
    navitime: NavitimeClient
    weather: WeatherClient


def get_travel_clients() -> TravelClients:
    return TravelClients(
        routes=RoutesClient(settings.google_maps_server_key, settings.use_routes_api),
        navitime=NavitimeClient(
            settings.rapidapi_key, settings.use_navitime, settings.navitime_max_calls
        ),
        weather=WeatherClient(settings.open_meteo_url),
    )
