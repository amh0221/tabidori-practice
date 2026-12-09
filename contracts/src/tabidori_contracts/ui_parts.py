"""생성형 UI 카탈로그 — Claude 가 조립하는 화면 부품과, 서버가 채우는 데이터 모델.

형식은 A2UI 1.0 이고 공통 칸(id 등)은 `a2ui-core` 에서 가져온다. 값의 종류는 A2UI 보다 **좁다** —
작은 렌더러(`frontend/src/renderer/`)가 그릴 수 있는 것만 연다.

| A2UI 가 여는 것 | 여기서 |
| --- | --- |
| 글자 · `{"@path"}` · 함수 호출(`@call`) | 글자 · `{"@path"}` 만(`Text`) |
| 이벤트 · 함수 호출 동작 | 이벤트만(`EventAction`) |
| 고정 자식 목록 · 템플릿 자식 | 고정 목록만(`children`) |

부품을 더하거나 칸을 바꿀 때는 `ui-part` 스킬을 따른다. 결정과 근거는 `notes/generative-ui.md`.
"""

import datetime as dt
from typing import Annotated, Literal

from a2ui.core.catalog.catalog import Catalog
from a2ui.core.catalog.components import ModelComponentApi
from a2ui.core.schema.common_types import ComponentId
from a2ui.core.schema.v1_0.common_types import (
    Action,
    ActionEventWrapper,
    ComponentCommon,
    DataBinding,
)
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    StrictStr,
    model_validator,
)

from tabidori_contracts.closure import Badge

CATALOG_ID = "https://tabidori.dev/catalogs/paper/v1.json"
A2UI_VERSION = "1.0"

Text = StrictStr | DataBinding
"""부품 글자. 그대로 쓰거나 데이터 모델 경로(`{"@path": "/..."}`)로 묶는다."""

Sticker = Literal[
    "maple", "sakura", "matcha", "rain", "snow", "torii", "onsen", "night", "onigiri", "sea"
]
"""한마디 옆에 붙는 그림. 그림은 `frontend/src/catalog/stickers/` 에 같은 이름으로 있다.

maple 단풍 · sakura 벚꽃 · matcha 말차 · rain 비 · snow 눈 · torii 절 · 신사 · onsen 온천 ·
night 야경 · onigiri 먹거리 · sea 바다
"""

SEASONAL: dict[Sticker, frozenset[int]] = {
    "sakura": frozenset({3, 4}),
    "maple": frozenset({10, 11, 12}),
    "snow": frozenset({12, 1, 2}),
}
"""계절이 있는 그림과 그 달. 여기 없는 그림은 언제든 붙는다."""


def sticker_fits(sticker: Sticker, day: dt.date) -> bool:
    """그 날짜의 달에 붙여도 되는 그림인가. 웹서버가 Claude 출력을 이걸로 거른다."""
    months = SEASONAL.get(sticker)
    return months is None or day.month in months


class _Spec(BaseModel):
    """A2UI 메시지 안의 값 — 모르는 칸은 받지 않고, 칸 이름은 camelCase(A2UI 관례)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# 동작
# 타입은 SDK 의 Action 그대로 둔다. 우리 모델로 감싸면 SDK 가 동작 칸으로 알아보지 못해
# 프롬프트에 "Map keys: event" 로 적히고, Claude 가 Event(...) 대신 {event: "..."} 를 써서
# 절반이 깨졌다(12/01 실측).
# 그래서 모양은 SDK 에 맡기고, 렌더러가 못 그리는 함수 호출 동작만 검사로 막는다.


def _event_only(v: object) -> object:
    if not isinstance(v, ActionEventWrapper):
        raise ValueError("이벤트 동작만 받는다 — 함수 호출 동작은 렌더러가 그리지 못한다")
    return v


EventAction = Annotated[Action, AfterValidator(_event_only)]
"""누르면 에이전트로 이벤트가 간다. Claude 는 Event("이름", {키: 값}) 으로 쓴다."""


# 배치


class ColumnComponent(ComponentCommon):
    """자식을 위에서 아래로 놓는다. 화면의 root 는 보통 이것."""

    component: Literal["Column"] = "Column"
    children: list[ComponentId] = Field(
        min_length=1, description="자식 부품 id. 적은 순서대로 놓인다"
    )


class RowComponent(ComponentCommon):
    """자식을 가로로 놓는다. 좁으면 줄을 바꾼다. 스팟 카드 2~3장을 나란히 둘 때."""

    component: Literal["Row"] = "Row"
    children: list[ComponentId] = Field(min_length=1, description="자식 부품 id. 왼쪽부터")


# Claude 가 글을 쓰는 부품


class NoteComponent(ComponentCommon):
    """어드바이저가 종이에 적는 짧은 한마디."""

    component: Literal["Note"] = "Note"
    text: Text = Field(
        description=(
            "한두 문장. 휴무 · 날씨 · 영업시간 같은 사실은 쓰지 않는다"
            " — 안내 부품과 카드가 보여 준다"
        )
    )
    tone: Literal["info", "caution"] | None = Field(
        default=None, description="caution 은 사용자가 다시 생각해 볼 일이 있을 때만"
    )
    sticker: Sticker | None = Field(
        default=None,
        description=(
            "사용자가 쓴 말과 맞는 그림이 있을 때만 하나. 맞는 게 없으면 비운다."
            " sakura 는 3~4월 · maple 은 10~12월 · snow 는 12~2월에만 쓴다"
        ),
    )


class SpotCardComponent(ComponentCommon):
    """스팟 후보 카드. 이름 · 사진 · 휴무 · 날씨 표시는 서버 데이터로 그린다."""

    component: Literal["SpotCard"] = "SpotCard"
    spot_id: str = Field(alias="spotId", description="주어진 spots 의 id 그대로")
    reason: Text = Field(description="이 사람에게 왜 맞는지 한 문장. 사용자가 쓴 말을 살린다")
    on_add: EventAction | None = Field(default=None, alias="onAdd", description="[담기] 이벤트")


class ChoiceChipsComponent(ComponentCommon):
    """칩 묶음으로 묻는다. 고르면 이벤트 context 에 value 가 붙어 간다."""

    component: Literal["ChoiceChips"] = "ChoiceChips"
    question: Text
    options: list[str] = Field(
        min_length=2, max_length=6, description='고를 말 2~6개. 글자 목록 — 예: ["오전", "오후"]'
    )
    on_choose: EventAction = Field(alias="onChoose")


class DateAskComponent(ComponentCommon):
    """날짜를 묻는 달력 카드. 날짜를 모를 때만.

    고르면 이벤트 context 에 date(YYYY-MM-DD)가 붙는다.
    """

    component: Literal["DateAsk"] = "DateAsk"
    question: Text = Field(description="왜 날짜가 필요한지 한 문장")
    on_pick: EventAction = Field(alias="onPick")


class MapFocusComponent(ComponentCommon):
    """지도의 종이새를 이 스팟으로 보낸다. 화면에는 그리지 않지만 root 아래에 넣는다. 한 번만."""

    component: Literal["MapFocus"] = "MapFocus"
    spot_id: str = Field(alias="spotId")


# 코드가 문장을 만드는 부품
# 한마디 설명만으로는 Claude 가 휴무 · 날씨를 쓰는 것을 막지 못했다(11/25 스파이크).
# 놓는 자리만 Claude 가 정하고, 문장은 데이터 모델의 사실로 화면이 만든다.


class ClosureNoticeComponent(ComponentCommon):
    """이 스팟이 그날 쉰다는 안내. facts 에 휴무가 없으면 아무것도 그리지 않는다."""

    component: Literal["ClosureNotice"] = "ClosureNotice"
    spot_id: str = Field(alias="spotId")


class WeatherNoticeComponent(ComponentCommon):
    """그날 날씨 안내. facts 에 날씨가 없으면 아무것도 그리지 않는다."""

    component: Literal["WeatherNotice"] = "WeatherNotice"


PART_MODELS: tuple[type[ComponentCommon], ...] = (
    ColumnComponent,
    RowComponent,
    NoteComponent,
    SpotCardComponent,
    ChoiceChipsComponent,
    DateAskComponent,
    MapFocusComponent,
    ClosureNoticeComponent,
    WeatherNoticeComponent,
)


class UiComponent(RootModel):
    """카탈로그의 부품 하나 — `component` 이름으로 갈린다."""

    root: Annotated[
        ColumnComponent
        | RowComponent
        | NoteComponent
        | SpotCardComponent
        | ChoiceChipsComponent
        | DateAskComponent
        | MapFocusComponent
        | ClosureNoticeComponent
        | WeatherNoticeComponent,
        Field(discriminator="component"),
    ]


# 서버가 채우는 데이터 모델
# Claude 는 스팟 id 와 이유만 쓴다. 화면이 그리는 사실은 서버가 updateDataModel 로 넣는다.


class SpotView(_Spec):
    """카드 · 안내가 그리는 스팟 정보(`/spots/{id}`)."""

    name: str = Field(description="한국어 이름")
    name_ja: str = Field(alias="nameJa", description="현지 표기")
    photo_url: str | None = Field(default=None, alias="photoUrl")
    indoor: bool = Field(description="실내면 비 예보에도 ☂ 표시를 하지 않는다")
    # 카드를 지도의 그 핀 옆에 놓는 데 쓴다.
    # 좌표가 없는 스팟(큐레이션 좌표 미입력)은 카드가 대화 패널에 남는다
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    ai_pick: bool = Field(
        default=False,
        alias="aiPick",
        description="큐레이션 밖에서 타비도리가 찾은 곳. 카드에 「AI 추천」을 붙인다",
    )


class Facts(_Spec):
    """그날의 사실(`/facts`). 검증 엔진 · 휴무 확인이 채운다."""

    closures: dict[str, Badge] = Field(
        default_factory=dict,
        description=(
            "스팟 id → 휴무 배지. red(전면) · orange(일부)만 안내하고 나머지는 표시하지 않는다"
        ),
    )
    weather: Literal["rain"] | None = Field(default=None, description="비 예보가 있으면 rain")


class SurfaceData(_Spec):
    """한 화면의 데이터 모델 루트."""

    spots: dict[str, SpotView] = Field(default_factory=dict)
    facts: Facts = Field(default_factory=Facts)


# 브라우저가 받는 A2UI 메시지
# 1.0 메시지 중 우리가 보내는 것만. 데이터 모델은 서버가 루트째(`/`) 한 번에 넣는다.


class CreateSurface(_Spec):
    surface_id: str = Field(alias="surfaceId")
    catalog_id: str = Field(alias="catalogId")
    components: list[UiComponent] = Field(default_factory=list)


class UpdateComponents(_Spec):
    """같은 id 의 부품을 바꾸거나 더한다. 끊어 받을 때 한마디 글자가 늘어나며 여러 번 온다."""

    surface_id: str = Field(alias="surfaceId")
    components: list[UiComponent]


class UpdateDataModel(_Spec):
    surface_id: str = Field(alias="surfaceId")
    path: Literal["/"] = "/"
    value: SurfaceData


class UiMessage(_Spec):
    """A2UI 1.0 메시지 하나. 네 칸 중 하나만 있다."""

    version: Literal["1.0"] = "1.0"
    create_surface: CreateSurface | None = Field(default=None, alias="createSurface")
    update_components: UpdateComponents | None = Field(default=None, alias="updateComponents")
    update_data_model: UpdateDataModel | None = Field(default=None, alias="updateDataModel")

    @model_validator(mode="after")
    def _one_body(self) -> "UiMessage":
        bodies = [self.create_surface, self.update_components, self.update_data_model]
        if sum(b is not None for b in bodies) != 1:
            raise ValueError("메시지 칸은 하나만 있어야 한다")
        return self


CATALOG = Catalog(CATALOG_ID, A2UI_VERSION, [ModelComponentApi(m) for m in PART_MODELS])
"""Claude 를 부르는 쪽에서 프롬프트 생성과 출력 검사에 쓴다."""
