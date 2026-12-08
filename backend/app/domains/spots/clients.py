"""Google Places API (New). 테스트에서는 get_places_client 를 가짜로 바꾼다."""

import datetime as dt
import logging
from dataclasses import dataclass
from functools import cache

import httpx

from app.core.config import settings
from app.core.errors import Unavailable
from app.core.rate_limit import RateLimit
from tabidori_contracts.spots import OpeningHours

log = logging.getLogger(__name__)

# 위치 편향 반경(m). Places API 상한은 50km
BIAS_RADIUS_M = 30_000.0


@dataclass
class FoundPlace:
    place_id: str
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None


@dataclass
class PlaceDetails:
    latitude: float | None
    longitude: float | None
    hours: list[OpeningHours]  # 비어 있으면 영업시간을 모름(판정하지 않음)


def _hm(point: dict) -> dt.time:
    return dt.time(int(point.get("hour", 0)) % 24, int(point.get("minute", 0)))


def opening_hours(regular: dict | None) -> list[OpeningHours]:
    """Places 의 regularOpeningHours.periods → 우리 영업시간 줄(1년 내내 · 요일 하나씩).
    Google 요일은 0 = 일요일, 우리는 0 = 월요일. 닫는 시각이 없으면 24시간,
    다음 날 새벽에 닫으면 그날 23:59 까지로 본다."""
    out: list[OpeningHours] = []
    for period in (regular or {}).get("periods") or []:
        start = period.get("open")
        if not start or "day" not in start:
            continue
        dows = [(int(start["day"]) + 6) % 7]
        end = period.get("close")
        if end is None:  # 닫는 시각이 없으면 매일 24시간(Google 표기)
            dows, open_t, close_t = list(range(7)), dt.time(0, 0), dt.time(23, 59)
        else:
            open_t = _hm(start)
            close_t = _hm(end) if end.get("day") == start["day"] else dt.time(23, 59)
        out.append(
            OpeningHours(
                start_md="01-01", end_md="12-31", dows=dows, open_time=open_t, close_time=close_t
            )
        )
    return out


class PlacesClient:
    BASE = "https://places.googleapis.com/v1"

    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None) -> None:
        self.api_key = api_key
        # 연결을 재사용하려고 클라이언트 하나를 계속 쓴다
        self._http = httpx.Client(base_url=self.BASE, timeout=10, transport=transport)

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def search(self, query: str, near: tuple[float, float] | None = None) -> list[FoundPlace]:
        body: dict = {"textQuery": query, "languageCode": "ko", "regionCode": "JP"}
        if near is not None:
            lat, lng = near
            body["locationBias"] = {
                "circle": {"center": {"latitude": lat, "longitude": lng}, "radius": BIAS_RADIUS_M}
            }
        try:
            res = self._http.post(
                "/places:searchText",
                headers={
                    "X-Goog-Api-Key": self.api_key,
                    "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,"
                    "places.location",
                },
                json=body,
            )
            res.raise_for_status()
            places = res.json().get("places", [])
        except (httpx.HTTPError, ValueError) as e:
            # 키 오류 · 한도 초과 · 타임아웃 · JSON 이 아닌 응답
            # — 처리 안 된 500 대신 「지금은 못 씀」. 원인은 로그로
            # (키 권한 오류는 403 본문에만 있다)
            body = e.response.text[:300] if isinstance(e, httpx.HTTPStatusError) else ""
            log.warning("장소 검색 실패: %r %s", e, body)
            raise Unavailable("장소 검색을 지금 쓸 수 없어요 — 잠시 뒤 다시 해 주세요") from e
        return [_parse(p) for p in places]

    def details(self, place_id: str) -> PlaceDetails | None:
        """큐레이션 밖 장소의 좌표 · 영업시간(검증용). 한 번 호출로 둘 다 받는다.
        검증 쪽이 30분만 보관하고(session_cache) DB 에는 저장하지 않는다."""
        try:
            res = self._http.get(
                f"/places/{place_id}",
                headers={
                    "X-Goog-Api-Key": self.api_key,
                    "X-Goog-FieldMask": "id,location,regularOpeningHours",
                },
            )
            if res.status_code == 404:
                return None
            res.raise_for_status()
            body = res.json()
        except (httpx.HTTPError, ValueError):
            return None
        loc = body.get("location") or {}
        return PlaceDetails(
            latitude=loc.get("latitude"),
            longitude=loc.get("longitude"),
            hours=opening_hours(body.get("regularOpeningHours")),
        )


def _parse(p: dict) -> FoundPlace:
    loc = p.get("location") or {}
    return FoundPlace(
        place_id=p["id"],
        name=(p.get("displayName") or {}).get("text", p["id"]),
        address=p.get("formattedAddress"),
        latitude=loc.get("latitude"),
        longitude=loc.get("longitude"),
    )


@cache
def get_places_client() -> PlacesClient:
    return PlacesClient(settings.google_maps_server_key)


@cache
def get_places_limit() -> RateLimit:
    return RateLimit(settings.places_per_minute, settings.places_daily_limit)
