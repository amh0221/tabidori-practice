# 설계: notes/generative-ui.md · notes/place-search.md
"""그래프 조각 → 브라우저 조각(SSE 중계).

브라우저로 보내기 전에 여기서 거른다: 계약에 안 맞는 메시지, 없는 스팟, 휴무 스팟 추천,
철 지난 계절 그림, 두 번째 질문 부품.
데이터를 가진 쪽이 웹서버라서 이 일은 그래프가 아니라 여기서 한다.

그래프가 장소 검색으로 확인한 스팟(found)은 화면 데이터에 더하고 이름을 장소 이름 표에 남긴다.
"""

import datetime as dt
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from pydantic import TypeAdapter, ValidationError

from tabidori_contracts.chat import A2uiEvent, ChatEvent, EndEvent, ErrorEvent, SayEvent
from tabidori_contracts.graph import GraphChunk
from tabidori_contracts.ui_parts import (
    NoteComponent,
    SpotView,
    SurfaceData,
    UiComponent,
    UiMessage,
    UpdateDataModel,
    sticker_fits,
)

log = logging.getLogger(__name__)
_chunk = TypeAdapter(GraphChunk)

FAILED = "첫 화면을 만들지 못했어요. 잠시 뒤 다시 시도해 주세요"
REPLY_FAILED = "답장을 받지 못했어요. 잠시 뒤 다시 보내 주세요"
# 이 부품들은 그 스팟이 있어야 그릴 수 있다. 휴무 안내는 휴무 스팟을 가리키는 게 정상이라 뺀다
_NEEDS_SPOT = {"SpotCard", "MapFocus", "ClosureNotice"}
_NOT_IF_CLOSED = {"SpotCard", "MapFocus"}
Remember = Callable[[dict[str, SpotView]], Awaitable[dict[str, tuple[str, str | None]]]]
"""찾은 스팟의 이름(우리가 붙인 것)을 장소 이름 표에 남기고,
표에 적힌 이름(한국어, 현지 표기)을 돌려준다.
이미 있던 이름(관리자가 고친 것 포함)이 이긴다 — 카드도 트레이와 같은 이름을 쓴다."""

# 묻는 부품. 하나를 고르면 그 값이 답장이 되어 화면을 갈아 끼우므로, 둘째는 답할 틈 없이 사라진다
_ASKS = {"ChoiceChips", "DateAsk"}


class _OneAsk:
    """질문 부품은 화면에 하나만. 프롬프트로 일러도 둘을 놓을 때가 있어 처음 것만 남긴다.
    부품은 여러 메시지에 걸쳐 오고 같은 부품이 다시 올 수 있어 id 로 기억한다."""

    def __init__(self) -> None:
        self.first: str | None = None

    def keep(self, c: UiComponent) -> bool:
        part = c.root
        if part.component not in _ASKS:
            return True
        if self.first is None:
            self.first = part.id
        if part.id != self.first:
            log.warning("두 번째 질문 부품을 뺌: %s", part.id)
            return False
        return True


def _keep(c: UiComponent, data: SurfaceData) -> bool:
    part = c.root
    spot_id = getattr(part, "spot_id", None)
    if part.component not in _NEEDS_SPOT or spot_id is None:
        return True
    if spot_id not in data.spots:
        log.warning("없는 스팟을 뺌: %s", spot_id)
        return False
    if part.component in _NOT_IF_CLOSED and data.facts.closures.get(spot_id) == "red":
        log.warning("휴무 스팟 추천을 뺌: %s", spot_id)
        return False
    return True


def _unseasonal(c: UiComponent, basis: dt.date) -> None:
    """프롬프트로 일러도 철 지난 그림을 고를 수 있다. 한마디는 살리고 그림만 뗀다."""
    part = c.root
    if isinstance(part, NoteComponent) and part.sticker and not sticker_fits(part.sticker, basis):
        log.warning("철 지난 그림을 뗌: %s (%s)", part.sticker, basis)
        part.sticker = None


def _filter(
    message: UiMessage, data: SurfaceData, basis: dt.date, asks: _OneAsk
) -> UiMessage | None:
    body = message.create_surface or message.update_components
    if body is None:
        return message
    kept = [c for c in body.components if _keep(c, data) and asks.keep(c)]
    for c in kept:
        _unseasonal(c, basis)
    if message.update_components and not kept:
        return None
    body.components = kept
    return message


def _data(surface_id: str, data: SurfaceData) -> A2uiEvent:
    return A2uiEvent(
        message=UiMessage(update_data_model=UpdateDataModel(surface_id=surface_id, value=data))
    )


async def relay(
    chunks: AsyncIterator[Any],
    data: SurfaceData,
    basis: dt.date,
    on_failure: Callable[[], Awaitable[None]] | None = None,
    failed: str = FAILED,
    remember: Remember | None = None,
) -> AsyncIterator[ChatEvent]:
    """조각을 받는 대로 거르고 넘긴다. 실패해도 끝 조각은 꼭 보낸다.

    `basis` 는 계절을 가늠하는 날 — 여행 날짜, 없으면 오늘.
    """
    asks = _OneAsk()  # 한 번 받는 동안 = 화면 하나
    surface: str | None = None  # 이미 데이터를 넣은 화면
    try:
        async for raw in chunks:
            try:
                chunk = _chunk.validate_python(raw)
            except ValidationError:
                log.warning("모르는 그래프 조각을 버림: %s", raw)
                continue
            if chunk.type == "say":
                yield SayEvent(text=chunk.text)
            elif chunk.type == "found":
                # 큐레이션을 다시 찾았으면 큐레이션 정보(사진 · 이름)를 그대로 둔다
                new = {i: v for i, v in chunk.spots.items() if i not in data.spots}
                data.spots.update(new)
                if remember and new:
                    try:
                        for i, (ko, ja) in (await remember(new)).items():
                            # 표에 먼저 있던 이름으로 맞춘다. 한 번 고친 이름이 카드에도 계속 나오게
                            view = data.spots[i]
                            data.spots[i] = view.model_copy(
                                update={"name": ko, "name_ja": ja or view.name_ja}
                            )
                    except Exception:
                        # 이름표를 못 남겨도 화면은 그린다 — 트레이는 장소 ID 로 대신 보인다
                        log.exception("찾은 스팟 이름을 남기지 못함")
                if surface is not None:
                    # 화면이 먼저 생겼으면 데이터를 다시 넣는다(보통은 찾은 다음에 화면을 짠다)
                    yield _data(surface, data)
            elif chunk.type == "problem":
                log.warning("SDK 가 받지 않은 블록: %s", chunk.detail)
            else:
                try:
                    message = UiMessage.model_validate(chunk.message)
                except ValidationError as e:
                    log.warning("계약에 안 맞는 메시지를 버림: %s", e)
                    continue
                if (filtered := _filter(message, data, basis, asks)) is None:
                    continue
                yield A2uiEvent(message=filtered)
                if created := filtered.create_surface:
                    # 화면이 생기자마자 데이터를 넣는다 — 카드가 이름 없이 그려지는 순간이 없게
                    surface = created.surface_id
                    yield _data(surface, data)
    except Exception:
        log.exception("첫 화면 스트림 실패")
        if on_failure:
            await on_failure()
        yield ErrorEvent(detail=failed)
    yield EndEvent()
