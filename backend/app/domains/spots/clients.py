"""Google Places API (New). 테스트에서는 get_places_client 를 가짜로 바꾼다."""

from dataclasses import dataclass

import httpx

from app.core.config import settings


@dataclass
class FoundPlace:
    place_id: str
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None


class PlacesClient:
    BASE = "https://places.googleapis.com/v1"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def search(self, query: str) -> list[FoundPlace]:
        res = httpx.post(
            f"{self.BASE}/places:searchText",
            headers={
                "X-Goog-Api-Key": self.api_key,
                "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,"
                "places.location",
            },
            json={"textQuery": query, "languageCode": "ko", "regionCode": "JP"},
            timeout=10,
        )
        res.raise_for_status()
        return [_parse(p) for p in res.json().get("places", [])]


def _parse(p: dict) -> FoundPlace:
    loc = p.get("location") or {}
    return FoundPlace(
        place_id=p["id"],
        name=(p.get("displayName") or {}).get("text", p["id"]),
        address=p.get("formattedAddress"),
        latitude=loc.get("latitude"),
        longitude=loc.get("longitude"),
    )


def get_places_client() -> PlacesClient:
    return PlacesClient(settings.google_maps_server_key)
