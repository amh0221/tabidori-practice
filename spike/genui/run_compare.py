# /// script
# requires-python = ">=3.12"
# dependencies = ["anthropic>=2.11.0", "a2ui-agent-sdk==0.12.1", "pydantic>=2.11"]
# ///
"""생성형 UI 스파이크 — 같은 세 입력을 A(A2UI Express) · B(자체 스키마)로 Claude 에게 조립시킨다.

실행(저장소 루트):  uv run spike/genui/run_compare.py [반복 횟수=2]
키는 저장소 루트 .env 의 ANTHROPIC_API_KEY, 모델은 INTAKE_MODEL(없으면 claude-sonnet-5-5).
결과: spike/genui/results/*.json · results/summary.md
"""

import json
import os
import sys
import time
from pathlib import Path

from anthropic import Anthropic

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from a2ui.processor.catalog_config import CatalogConfig  # noqa: E402
from a2ui.processor.generator import A2uiGenerator  # noqa: E402
from catalog_a2ui import CATALOG, CATALOG_ID  # noqa: E402
from scenarios import SCENARIOS, SPOTS, context_for  # noqa: E402
from schema_own import Screen  # noqa: E402

ROLE = """너는 일본 소도시 여행 어드바이저다. 사용자의 종이새가 지도에 막 내려앉았다.
첫 화면을 짠다 — 이 사람이 다음에 무엇을 하면 좋을지 보이게.
- 스팟은 주어진 spots 의 id 만 쓴다. 지어내지 않는다.
- 휴무 · 날씨 같은 사실은 facts 에 있는 것만 반영한다.
- 숫자 · 영업시간을 문장에 쓰지 않는다(카드가 보여 준다).
- 사용자가 쓴 말을 살린다. 빠진 정보가 있으면 무엇을 물을지 네가 정한다.
- 화면은 짧게. 부품은 꼭 필요한 것만."""


def load_env() -> None:
    env = HERE.parents[1] / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            if v.strip() and k.strip() not in os.environ:
                os.environ[k.strip()] = v.strip().strip('"')


def check_spots(ids: list[str], closed: list[str]) -> list[str]:
    """서버가 할 검사: 없는 스팟 · 휴무 스팟 추천."""
    problems = [f"없는 스팟 {i}" for i in ids if i not in SPOTS]
    problems += [f"휴무 스팟 추천 {i}" for i in ids if i in closed]
    return problems


def run_a(client: Anthropic, model: str, ctx: dict) -> dict:
    proc = A2uiGenerator([CatalogConfig(CATALOG)]).create_processor(
        {"1.0": {"supportedCatalogIds": [CATALOG_ID]}}
    )
    system = ROLE + "\n\n" + proc.prompt_snippet
    t0 = time.perf_counter()
    first = None
    text = ""
    with client.messages.stream(
        model=model,
        max_tokens=1500,
        system=system,
        messages=[{"role": "user", "content": json.dumps(ctx, ensure_ascii=False)}],
    ) as stream:
        for chunk in stream.text_stream:
            if first is None:
                first = time.perf_counter() - t0
            text += chunk
        final = stream.get_final_message()
    total = time.perf_counter() - t0
    out = {"raw": text, "first_token_s": round(first or total, 2), "total_s": round(total, 2)}
    out["usage"] = {"in": final.usage.input_tokens, "out": final.usage.output_tokens}
    try:
        parts = proc.parse_response(text)
        msgs = [
            m.model_dump(by_alias=True, exclude_none=True)
            for p in parts
            if hasattr(p, "a2ui")
            for m in p.a2ui
        ]
        comps = [c for m in msgs for c in (m.get("createSurface") or {}).get("components", [])]
        comps += [c for m in msgs for c in (m.get("updateComponents") or {}).get("components", [])]
        out["messages"] = msgs
        out["say"] = " ".join(p.text for p in parts if hasattr(p, "text")).strip()
        ids = [c["spotId"] for c in comps if "spotId" in c]
        out["parts"] = [c["component"] for c in comps]
        out["problems"] = check_spots(ids, ctx["facts"]["closed_on_date"])
        out["valid"] = True
    except Exception as e:  # 스파이크: 실패 모양을 그대로 기록
        out["valid"] = False
        out["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    return out


def run_b(client: Anthropic, model: str, ctx: dict) -> dict:
    t0 = time.perf_counter()
    try:
        msg = client.messages.parse(
            model=model,
            max_tokens=1500,
            system=ROLE,
            messages=[{"role": "user", "content": json.dumps(ctx, ensure_ascii=False)}],
            output_format=Screen,
        )
    except Exception as e:
        return {"valid": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
    total = time.perf_counter() - t0
    screen = msg.parsed_output
    out = {
        "total_s": round(total, 2),
        "usage": {"in": msg.usage.input_tokens, "out": msg.usage.output_tokens},
    }
    if screen is None:
        return {**out, "valid": False, "error": f"parsed_output 없음 ({msg.stop_reason})"}
    data = screen.model_dump()
    ids = [i["spot_id"] for p in data["parts"] if p["part"] == "spot_cards" for i in p["items"]]
    ids += [screen.focus_spot] if screen.focus_spot else []
    out.update(
        screen=data,
        say=screen.say,
        parts=[p["part"] for p in data["parts"]],
        problems=check_spots(ids, ctx["facts"]["closed_on_date"]),
        valid=True,
    )
    return out


def main() -> None:
    load_env()
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("ANTHROPIC_API_KEY 가 없어요 (.env)")
    model = os.environ.get("INTAKE_MODEL") or "claude-sonnet-5-5"
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    client = Anthropic(api_key=key, max_retries=1, timeout=60)
    res_dir = HERE / "results"
    res_dir.mkdir(exist_ok=True)
    rows = []
    for sc in SCENARIOS:
        ctx = context_for(sc["trip"])
        for n in range(1, runs + 1):
            for name, fn in (("a2ui", run_a), ("own", run_b)):
                out = fn(client, model, ctx)
                out.update(approach=name, scenario=sc["key"], title=sc["title"], run=n, model=model)
                (res_dir / f"{name}-{sc['key']}-{n}.json").write_text(
                    json.dumps(out, ensure_ascii=False, indent=2)
                )
                rows.append(out)
                print(
                    f"{name:5} {sc['key']:10} #{n} valid={out['valid']} "
                    f"t={out.get('total_s')}s first={out.get('first_token_s', '-')} "
                    f"out={out.get('usage', {}).get('out')} parts={out.get('parts')} "
                    f"problems={out.get('problems')} {out.get('error', '')}"
                )
    lines = [
        "| 방식 | 입력 | # | 유효 | 전체(s) | 첫 토큰(s) | 출력 토큰 | 부품 | 문제 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        parts = " · ".join(r.get("parts", [])) or r.get("error", "")
        problems = ", ".join(r.get("problems", [])) or "-"
        cells = [
            r["approach"],
            r["title"],
            r["run"],
            r["valid"],
            r.get("total_s", "-"),
            r.get("first_token_s", "-"),
            r.get("usage", {}).get("out", "-"),
            parts,
            problems,
        ]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    (res_dir / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
