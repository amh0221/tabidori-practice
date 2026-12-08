"""생성형 UI 카탈로그 계약 — 실제 Claude 출력이 통과하고, 렌더러가 못 그리는 값은 막히는가."""

import datetime as dt
import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from app.main import app
from tabidori_contracts.ui_parts import (
    CATALOG,
    CATALOG_ID,
    PART_MODELS,
    Sticker,
    SurfaceData,
    UiComponent,
    UiMessage,
    sticker_fits,
)

FIXTURES = Path(__file__).parents[2] / "contracts" / "fixtures" / "genui"
OUTPUTS = sorted(p for p in FIXTURES.glob("*.json") if p.name != "data.json")


def components(path: Path) -> list[dict]:
    out = []
    for m in json.loads(path.read_text())["messages"]:
        body = m.get("createSurface") or m.get("updateComponents") or {}
        out += body.get("components", [])
    return out


def test_견본_출력이_있다():
    assert len(OUTPUTS) >= 7


@pytest.mark.parametrize("path", OUTPUTS, ids=lambda p: p.stem)
def test_실제_출력의_부품은_모두_계약을_통과한다(path: Path):
    for c in components(path):
        UiComponent.model_validate(c)


@pytest.mark.parametrize("path", OUTPUTS, ids=lambda p: p.stem)
def test_실제_출력의_메시지는_브라우저_계약을_통과한다(path: Path):
    for m in json.loads(path.read_text())["messages"]:
        UiMessage.model_validate(m)


@pytest.mark.parametrize("path", OUTPUTS, ids=lambda p: p.stem)
def test_실제_출력은_우리_카탈로그를_쓴다(path: Path):
    for m in json.loads(path.read_text())["messages"]:
        assert m["version"] == "1.0"
        if "createSurface" in m:
            assert m["createSurface"]["catalogId"] == CATALOG_ID


def test_서버_데이터_견본도_계약을_통과한다():
    data = json.loads((FIXTURES / "data.json").read_text())
    for facts in data["factsByScenario"].values():
        SurfaceData.model_validate({"spots": data["spots"], "facts": facts})


@pytest.mark.parametrize(
    "bad",
    [
        # 렌더러가 못 그리는 값 — 함수 호출
        {"id": "n", "component": "Note", "text": {"call": "formatString", "args": {}}},
        # 함수 호출 동작
        {
            "id": "c",
            "component": "ChoiceChips",
            "question": "언제?",
            "options": ["오전", "오후"],
            "onChoose": {"functionCall": {"call": "openUrl", "args": {}}},
        },
        # 템플릿 자식
        {"id": "r", "component": "Column", "children": {"componentId": "a", "path": "/xs"}},
        # 목록에 없는 스티커
        {"id": "n", "component": "Note", "text": "단풍", "sticker": "unicorn"},
        # 모르는 칸
        {"id": "n", "component": "Note", "text": "단풍", "color": "red"},
        # 모르는 부품
        {"id": "b", "component": "Banner"},
    ],
    ids=["함수호출_값", "함수호출_동작", "템플릿_자식", "없는_스티커", "모르는_칸", "모르는_부품"],
)
def test_렌더러가_못_그리는_출력은_막힌다(bad: dict):
    with pytest.raises(ValidationError):
        UiComponent.model_validate(bad)


def test_카탈로그와_부품_목록이_같다():
    names = {m.model_fields["component"].default for m in PART_MODELS}
    assert set(CATALOG.components) == names
    assert CATALOG.catalog_id == CATALOG_ID


def test_스티커_그림이_목록과_같다():
    folder = Path(__file__).parents[2] / "frontend" / "src" / "catalog" / "stickers"
    assert {p.stem for p in folder.glob("*.svg")} == set(get_args(Sticker))


def test_OpenAPI에_카탈로그_타입이_실린다():
    schemas = app.openapi()["components"]["schemas"]
    assert "UiComponent" in schemas
    assert "SurfaceData" in schemas
    mapping = schemas["UiComponent"]["discriminator"]["mapping"]
    assert set(mapping) == {m.model_fields["component"].default for m in PART_MODELS}


def test_글자_칸에는_함수_호출이_열려_있지_않다():
    # 동작 칸(on*)은 SDK 의 Action 을 그대로 써서 스키마에는 함수 호출이 보인다 — 검사로 막는다
    for model in PART_MODELS:
        props = model.model_json_schema(by_alias=True)["properties"]
        for name, prop in props.items():
            if name.startswith(("on", "@")):
                continue
            assert "FunctionCall" not in json.dumps(prop), f"{model.__name__}.{name}"


@pytest.mark.parametrize(
    ("sticker", "month", "fits"),
    [
        ("sakura", 4, True),
        ("sakura", 12, False),
        ("maple", 12, True),
        ("maple", 9, False),
        ("snow", 1, True),
        ("snow", 3, False),
        ("matcha", 7, True),
    ],
)
def test_계절_그림은_그_달에만_붙는다(sticker, month, fits):
    assert sticker_fits(sticker, dt.date(2026, month, 1)) is fits
