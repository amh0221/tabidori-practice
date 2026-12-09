# 설계: notes/place-search.md
"""장소 찾기 — Claude 가 아는 실제 장소를 웹서버의 MCP 도구(search_places)로 확인한다.

Claude 가 지어낸 곳 · 잘못 기억한 곳이 카드가 되지 않게, 찾은 장소 ID 만 화면에 쓴다.
일정 · 지역은 코드가 묶는다 — Claude 에게 plan_id 를 맡기면 남의 일정 몫을 쓸 수 있다.
"""

import logging
import math
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from tabidori_contracts.graph import FoundChunk
from tabidori_contracts.ui_parts import SpotView

log = logging.getLogger(__name__)

# 한 번 답할 때 찾는 횟수 상한. 장소 검색은 부를 때마다 요금이 나가고,
# 웹서버도 일정(대화)마다 1분에 PLACES_PER_MINUTE 번으로 막는다(기본 10)
MAX_NAMES = 6
NOT_FOUND_NOW = "지금은 장소를 찾을 수 없어요"
# 장소 검색은 지역 근처를 「먼저」 볼 뿐 막지는 않는다
# — 교토 일정에 도쿄 가게가 걸린 적이 있다(12/08).
# 지역 착지 좌표에서 이보다 먼 결과는 버린다
# (교토 시내 끝에서 끝이 약 20km, 아라시야마 · 오하라까지 넉넉히)
MAX_KM = 40.0


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """두 좌표 사이 거리(km, 구면 근사)."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = (
        math.sin((la2 - la1) / 2) ** 2
        + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(h))


TOOL = {
    "name": "find_places",
    "description": (
        "네가 아는 실제 장소가 지도에 있는지 확인하고 장소 ID 를 받는다. "
        "큐레이션 spots 로 모자랄 때만 쓴다. 확인된 id 만 SpotCard · MapFocus 에 쓸 수 있다. "
        f"한 번 답할 때 모두 합쳐 {MAX_NAMES}곳까지."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "places": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_NAMES,
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "한국어 이름(카드 제목)"},
                        "name_ja": {"type": "string", "description": "현지 표기. 이 말로 찾는다"},
                        "indoor": {"type": "boolean", "description": "실내인가"},
                    },
                    "required": ["name", "name_ja", "indoor"],
                },
            }
        },
        "required": ["places"],
    },
}


class McpError(Exception):
    """도구를 부르지 못했거나 도구가 실패했다. 문장은 Claude 에게 그대로 보여 줘도 된다."""


McpCall = Callable[[str, dict[str, Any]], Awaitable[Any]]


async def call_mcp(name: str, arguments: dict[str, Any]) -> Any:
    """웹서버 /mcp 의 도구 하나를 부른다. 웹서버가 요청 하나에 JSON 하나로 답한다(stateless)."""
    url = os.environ.get("MCP_URL") or "http://localhost:8000/mcp"
    token = os.environ.get("MCP_TOKEN") or ""
    if not token:
        raise McpError("MCP_TOKEN 이 없어 도구를 부를 수 없음")
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.post(url, json=body, headers=headers)
        res.raise_for_status()
        result = res.json()["result"]
    except (httpx.HTTPError, ValueError, KeyError) as e:
        log.warning("MCP %s 실패: %r", name, e)
        raise McpError("도구 서버에 닿지 못함") from e
    if result.get("isError"):
        # SDK 가 "Error executing tool <이름>: " 을 앞에 붙인다 — 서비스가 던진 문장만
        raise McpError(result["content"][0]["text"].split(": ", 1)[-1])
    out = result.get("structuredContent") or {}
    # 목록을 돌려주는 도구는 {"result": [...]} 로 싸여 온다
    return out["result"] if set(out) == {"result"} else out


@dataclass
class Finder:
    """한 번 답하는 동안의 장소 찾기. 찾은 것은 found 에 모으고, 새로 찾을 때마다 내보낸다."""

    # 일정 ID = 스레드 ID. 웹서버가 검색 상한을 일정마다 센다
    plan_id: str | None
    area_id: int
    emit: Callable[[dict[str, Any]], None]
    # 지역 착지 좌표. 없으면 거리로 거르지 않는다
    center: tuple[float, float] | None = None
    found: dict[str, SpotView] = field(default_factory=dict)
    # 테스트가 바꿔 끼운다. 비우면 웹서버 /mcp 를 부른다
    call: McpCall | None = None
    used: int = 0

    def known(self, name_ja: str) -> str | None:
        """앞 답장에서 이미 찾은 곳이면 다시 검색하지 않는다(요금 · 상한)."""
        return next((i for i, v in self.found.items() if v.name_ja == name_ja), None)

    def near(self, hit: dict[str, Any]) -> bool:
        if self.center is None:
            return True
        return distance_km(self.center, (hit["latitude"], hit["longitude"])) <= MAX_KM

    async def run(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        """Claude 의 도구 호출 하나 → (Claude 에게 돌려줄 결과 글, 실패인가)."""
        if name != TOOL["name"]:
            return f"없는 도구: {name}", True
        new: dict[str, SpotView] = {}
        lines: list[str] = []
        failed = False
        for want in args.get("places", []):
            ko, ja = str(want.get("name", "")), str(want.get("name_ja", ""))
            if (pid := self.known(ja)) is not None:
                lines.append(f"{ko}: id {pid}")
                continue
            if self.used >= MAX_NAMES:
                lines.append(f"{ko}: 이번 답에서 더 찾을 수 없음(상한)")
                continue
            self.used += 1
            try:
                if not self.plan_id:
                    raise McpError("일정 ID 가 없어 찾을 수 없음")
                call = self.call or call_mcp
                args_ = {"plan_id": self.plan_id, "query": ja, "area_id": self.area_id}
                hits = await call("search_places", args_)
            except McpError as e:
                log.warning("장소 찾기 실패(%s): %s", ja, e)
                failed = True
                lines.append(f"{ko}: 찾지 못함 — {NOT_FOUND_NOW}")
                continue
            placed = [h for h in hits if h.get("latitude") is not None and h.get("longitude")]
            hit = next((h for h in placed if self.near(h)), None)
            if hit is None:
                why = "이 지역 근처에 없음" if placed else "지도에 없음"
                lines.append(f"{ko}: {why}. 말없이 빼고 추천하지 않는다")
                continue
            pid = hit["place_id"]
            # 이름은 Claude 가 붙인 것 — Google 이름은 약관상 남기지 않는다
            new[pid] = SpotView(
                name=ko,
                name_ja=ja,
                indoor=bool(want.get("indoor")),
                lat=hit["latitude"],
                lng=hit.get("longitude"),
                ai_pick=not hit.get("is_curated", False),
            )
            lines.append(f"{ko}: id {pid}")
        if new:
            self.found.update(new)
            self.emit(found_chunk(new))
        # 하나도 못 찾고 실패만 있으면 실패로 알린다 — Claude 가 사과하고 큐레이션만으로 짠다
        return "\n".join(lines), failed and not new


def found_chunk(spots: dict[str, SpotView]) -> dict[str, Any]:
    return FoundChunk(spots=spots).model_dump(by_alias=True, mode="json")


def found_note(found: dict[str, SpotView]) -> str:
    """앞 답장에서 찾아 둔 곳. 다시 쓸 때 검색하지 않게 id 를 알려 준다."""
    lines = [f"- {v.name} (id: {i})" for i, v in found.items()]
    return "[찾아 둔 장소]\n" + "\n".join(lines)


def dump(found: dict[str, SpotView]) -> dict[str, Any]:
    """그래프 상태에 남기는 모양(JSON)."""
    return {i: v.model_dump(mode="json") for i, v in found.items()}


def load(raw: dict[str, Any] | None) -> dict[str, SpotView]:
    return {i: SpotView.model_validate(v) for i, v in (raw or {}).items()}
