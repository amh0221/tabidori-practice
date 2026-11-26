"""A안: 우리 종이 부품을 A2UI v1.0 카탈로그로. Pydantic 모델이 원본이다(ModelComponentApi)."""

from typing import Literal

from a2ui.core.basic_catalog.v1_0.components import COLUMN_COMPONENT_API, ROW_COMPONENT_API
from a2ui.core.catalog.catalog import Catalog
from a2ui.core.catalog.components import ModelComponentApi
from a2ui.core.schema.v1_0.common_types import Action, ComponentCommon, DynamicString
from pydantic import Field


class NoteComponent(ComponentCommon):
    """어드바이저가 종이에 적는 짧은 한마디."""

    component: Literal["Note"] = "Note"
    text: DynamicString = Field(
        ...,
        description="한두 문장. 영업시간 · 휴무 · 날씨 같은 사실은 쓰지 않는다(카드가 보여 준다)",
    )
    tone: Literal["info", "caution"] | None = Field(
        default=None, description="caution 은 주의할 때만"
    )


class SpotCardComponent(ComponentCommon):
    """스팟 후보 카드. 이름 · 사진 · 휴무 표시는 서버가 채운다."""

    component: Literal["SpotCard"] = "SpotCard"
    spot_id: str = Field(..., alias="spotId", description="주어진 spots 의 id 그대로")
    reason: DynamicString = Field(
        ..., description="이 사람에게 왜 맞는지 한 문장(사용자가 쓴 말을 살려서)"
    )
    on_add: Action | None = Field(default=None, alias="onAdd", description="[담기] 이벤트")


class ChoiceChipsComponent(ComponentCommon):
    """칩 묶음으로 묻는다. 고르면 이벤트가 간다."""

    component: Literal["ChoiceChips"] = "ChoiceChips"
    question: DynamicString
    options: list[str] = Field(..., min_length=2, max_length=6)
    on_choose: Action = Field(..., alias="onChoose")


class DateAskComponent(ComponentCommon):
    """날짜를 묻는 달력 카드. 날짜가 없을 때만 쓴다."""

    component: Literal["DateAsk"] = "DateAsk"
    question: DynamicString = Field(..., description="왜 날짜가 필요한지 한 문장")
    on_pick: Action = Field(..., alias="onPick")


class MapFocusComponent(ComponentCommon):
    """지도에서 종이새를 이 스팟으로 보낸다. 화면에는 그리지 않는다. 한 번만."""

    component: Literal["MapFocus"] = "MapFocus"
    spot_id: str = Field(..., alias="spotId")


CATALOG_ID = "https://tabidori.dev/catalogs/paper/v1.json"

CATALOG = Catalog(
    CATALOG_ID,
    "1.0",
    [
        COLUMN_COMPONENT_API,
        ROW_COMPONENT_API,
        ModelComponentApi(NoteComponent),
        ModelComponentApi(SpotCardComponent),
        ModelComponentApi(ChoiceChipsComponent),
        ModelComponentApi(DateAskComponent),
        ModelComponentApi(MapFocusComponent),
    ],
)
