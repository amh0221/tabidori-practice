"""생성형 UI 카탈로그 모델을 OpenAPI 스키마 목록에 끼워 넣는다 — 프론트 타입 생성(`gen:api`)용.

아직 이 모델을 주고받는 API 가 없어 FastAPI 가 스스로 싣지 않는다. 타입만 뽑으려고 가짜 API 를 두면
Swagger 에 구현할 일처럼 보여서 이쪽을 골랐다. **화면 스트림 API 가 생기면 그 응답 선언이 이 모델을
참조하게 하고 이 파일을 지운다.**
"""

from typing import Any

from fastapi import FastAPI
from pydantic.json_schema import models_json_schema

from tabidori_contracts.ui_parts import SurfaceData, UiComponent

REF = "#/components/schemas/{model}"


def ui_part_schemas() -> dict[str, Any]:
    _, top = models_json_schema(
        [(UiComponent, "validation"), (SurfaceData, "validation")], ref_template=REF
    )
    return top["$defs"]


def install(app: FastAPI) -> None:
    """`app.openapi()` 결과에 카탈로그 스키마를 더한다. 이름이 겹치면 덮지 않고 멈춘다."""
    base = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            schema = base()
            schemas = schema.setdefault("components", {}).setdefault("schemas", {})
            for name, body in ui_part_schemas().items():
                if name in schemas and schemas[name] != body:
                    raise RuntimeError(f"OpenAPI 스키마 이름이 겹쳐요: {name}")
                schemas[name] = body
        return app.openapi_schema

    app.openapi = openapi
