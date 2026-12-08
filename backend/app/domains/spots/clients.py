"""Google Places API (New). 테스트에서는 get_places_client 를 가짜로 바꾼다."""

from dataclasses import dataclass
from functools import cache

import httpx

from app.core.config import settings
from app.core.errors import Unavailable
from app.core.rate_limit import RateLimit

# 위치 편향 반경(m). Places API 상한은 50km
BIAS_RADIUS_M = 30_000.0


@dataclass
class FoundPlace:
    place_id: str
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None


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
            # — 처리 안 된 500 대신 「지금은 못 씀」
            raise Unavailable("장소 검색을 지금 쓸 수 없어요 — 잠시 뒤 다시 해 주세요") from e
        return [_parse(p) for p in places]

    def location(self, place_id: str) -> tuple[float, float] | None:
        """큐레이션 밖 장소 좌표(검증용). 저장하지 않고 그때그때 묻는다."""
        try:
            res = self._http.get(
                f"/places/{place_id}",
                headers={"X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": "id,location"},
            )
            if res.status_code == 404:
                return None
            res.raise_for_status()
            loc = res.json().get("location") or {}
        except (httpx.HTTPError, ValueError):
            return None
        if "latitude" not in loc:
            return None
        return loc["latitude"], loc["longitude"]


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
