"""메인 그래프 — 일정 하나 = 스레드 하나.

착지 때 첫 화면을 짜고, 그 뒤로는 답장마다 대화를 이어 간다.
"""

from typing import Annotated, Any, Literal, NotRequired, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from agent import first_view, places, reply, ui
from tabidori_contracts.graph import FirstViewInput, TraySpot


class MainState(TypedDict):
    # 착지 때 웹서버가 넘긴 일정 · 후보 · 사실. 답장도 이걸 상황으로 쓴다
    start: NotRequired[dict[str, Any]]
    # 첫 화면부터의 대화. 답장은 사용자 말 하나를 여기에 더해 들어온다
    messages: Annotated[list[AnyMessage], add_messages]
    # 지금 트레이(담은 순서). 답장마다 웹서버가 새로 넣는다 — 대화 기록에는 남기지 않는다
    tray: NotRequired[list[dict[str, Any]]]
    # 장소 검색으로 확인한 곳(장소 ID → 카드 정보). 다음 답장도 이 카드를 다시 쓸 수 있게 남긴다
    found: NotRequired[dict[str, Any]]


def _said(raw: str) -> AIMessage:
    # 빈 답을 기록하면 다음 요청에서 Claude API 가 빈 차례를 거절한다
    return AIMessage(raw if raw.strip() else "(말 없이 끝냄)")


def _tools(finder: places.Finder) -> ui.Tools:
    return ui.Tools(specs=[places.TOOL], run=finder.run)


def _plan_id(config: RunnableConfig) -> str | None:
    # 스레드 하나 = 일정 하나(스레드 ID 가 일정 ID). Claude 가 아니라 실행 설정에서 꺼낸다
    return (config.get("configurable") or {}).get("thread_id")


async def first(state: MainState, config: RunnableConfig) -> dict:
    # 입력 스키마만으로는 검사되지 않는다 — 첫 노드에서 직접(contracts 규칙)
    inp = FirstViewInput.model_validate(state["start"])
    emit = get_stream_writer()
    # 지역은 코드가 묶는다 — Claude 는 무엇을 찾을지만 정한다
    finder = places.Finder(
        plan_id=_plan_id(config), area_id=inp.area_id, emit=emit, center=inp.area_center
    )
    raw = await first_view.compose(inp, emit, tools=_tools(finder))
    # 첫 화면도 대화로 남긴다 — 다음 답장이 상황과 처음 보여 준 화면을 알아야 해서
    return {
        "messages": [HumanMessage(first_view.user_message(inp)), _said(raw)],
        "found": places.dump(finder.found),
    }


async def answer(state: MainState, config: RunnableConfig) -> dict:
    tray = [TraySpot.model_validate(t) for t in state.get("tray", [])]
    inp = FirstViewInput.model_validate(state["start"])
    emit = get_stream_writer()
    finder = places.Finder(
        plan_id=_plan_id(config),
        area_id=inp.area_id,
        emit=emit,
        center=inp.area_center,
        found=places.load(state.get("found")),
    )
    note = ""
    if finder.found:
        # 웹서버는 답장마다 큐레이션만 안다 — 앞서 찾은 곳을 먼저 알려 카드가 걸러지지 않게
        emit(places.found_chunk(finder.found))
        note = places.found_note(finder.found)
    raw = await reply.compose(state["messages"], emit, tray=tray, found=note, tools=_tools(finder))
    return {"messages": [_said(raw)], "found": places.dump(finder.found)}


def route(state: MainState) -> Literal["first", "answer"]:
    # 대화가 아직 없으면 착지(첫 화면), 있으면 답장
    return "answer" if any(m.type == "ai" for m in state.get("messages", [])) else "first"


builder = StateGraph(MainState)
builder.add_node("first", first)
builder.add_node("answer", answer)
builder.add_conditional_edges(START, route)
builder.add_edge("first", END)
builder.add_edge("answer", END)
graph = builder.compile()
