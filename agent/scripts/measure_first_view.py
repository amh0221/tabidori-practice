"""첫 화면 실측 — 생각 설정별로 첫 부품까지 · 끝까지 시간과 토큰을 잰다. Claude 를 실제로 부른다.

    docker compose run --rm agent uv run python scripts/measure_first_view.py [반복] [생각]

반복 기본 2, 생각 기본 between_tools. 생각은 쉼표로 여럿: between_tools,adaptive

결과: 받은 출력은 contracts/fixtures/genui/ 에 견본으로 저장하고, 표는 화면에 찍는다.
"""

import asyncio
import json
import os
import sys
import time
from datetime import date, datetime
from pathlib import Path

from anthropic import AsyncAnthropic

from agent import first_view
from tabidori_contracts.graph import FirstViewInput

OUT = Path(__file__).resolve().parents[2] / "contracts" / "fixtures" / "genui"
# 다시 재도 앞의 결과를 덮지 않게 시각까지
STAMP = datetime.now().strftime("%m%d-%H%M")

SPOTS = [
    {"id": "tofukuji", "name": "도후쿠지", "tags": ["단풍", "절"], "indoor": False},
    {"id": "eikando", "name": "에이칸도", "tags": ["단풍", "야경", "절"], "indoor": False},
    {"id": "nanzenji", "name": "난젠지", "tags": ["단풍", "절", "산책"], "indoor": False},
    {"id": "kiyomizu", "name": "기요미즈데라", "tags": ["절", "전망"], "indoor": False},
    {"id": "ippodo", "name": "잇포도 차호", "tags": ["말차", "카페"], "indoor": True},
    {"id": "museum", "name": "교토 국립박물관", "tags": ["박물관"], "indoor": True},
]
# 장면 이름 · 사실은 data.json 의 factsByScenario 와 같다
SCENARIOS = {
    "no-date": ("교토 · 단풍 · 날짜 없음", None, "단풍이랑 말차", {}),
    "date-rain": (
        "교토 · 그날 비 · 단풍",
        date(2026, 12, 13),
        "단풍이랑 말차",
        {"closures": {"ippodo": "red"}, "weather": "rain"},
    ),
    "area-only": ("교토 · 지역만", None, None, {}),
}


async def one(client: AsyncAnthropic, key: str, mode: str, n: int) -> dict:
    title, day, wish, facts = SCENARIOS[key]
    inp = FirstViewInput(
        area="교토",
        date=day,
        today=date.today(),
        modes=["walk", "transit"],
        wish=wish,
        spots=SPOTS,
        facts=facts,
    )
    usage: dict = {}
    raw: list[str] = []

    async def text(system: str, user: str):
        extra = {} if mode == "adaptive" else {"thinking": {"type": mode}}
        async with client.messages.stream(
            model=os.environ.get("CHAT_MODEL") or "claude-sonnet-5-5",
            max_tokens=4000,
            system=system,
            messages=[{"role": "user", "content": user}],
            **extra,
        ) as s:
            async for chunk in s.text_stream:
                raw.append(chunk)
                yield chunk
            final = await s.get_final_message()
            usage.update(inp=final.usage.input_tokens, out=final.usage.output_tokens)

    chunks: list[dict] = []
    first: float | None = None
    t0 = time.perf_counter()

    def emit(c: dict) -> None:
        nonlocal first
        if c["type"] == "a2ui" and first is None:
            first = time.perf_counter() - t0
        chunks.append(c)

    await first_view.compose(inp, emit, text)
    total = time.perf_counter() - t0
    label = mode
    result = {
        "scenario": key,
        "title": title,
        "model": f"{os.environ.get('CHAT_MODEL') or 'claude-sonnet-5-5'} · {label}",
        "say": "".join(c["text"] for c in chunks if c["type"] == "say").strip() or None,
        "messages": [c["message"] for c in chunks if c["type"] == "a2ui"],
        "raw": "".join(raw),
        "measure": {
            "first_part_s": round(first, 2) if first else None,
            "total_s": round(total, 2),
            "usage": usage,
            "problems": [c["detail"] for c in chunks if c["type"] == "problem"],
        },
    }
    (OUT / f"{key}-{STAMP}-{label}-{n}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    return result


async def main() -> None:
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    modes = (sys.argv[2] if len(sys.argv) > 2 else "between_tools").split(",")
    client = AsyncAnthropic(max_retries=1, timeout=90)
    print("| 장면 | 생각 | # | 첫 부품(s) | 끝(s) | 출력 토큰 | 문제 |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for key in SCENARIOS:
        for mode in modes:
            for n in range(1, runs + 1):
                r = await one(client, key, mode, n)
                m = r["measure"]
                problems = ", ".join(m["problems"]) or "-"
                print(
                    f"| {key} | {mode} | {n} | {m['first_part_s']} | "
                    f"{m['total_s']} | {m['usage'].get('out')} | {problems} |"
                )


if __name__ == "__main__":
    asyncio.run(main())
