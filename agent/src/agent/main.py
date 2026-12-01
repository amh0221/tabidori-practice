"""메인 그래프 — 일정 하나 = 스레드 하나. 지금은 착지 직후 첫 화면 노드만 있다."""

from typing import Any, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from agent.first_view import compose
from tabidori_contracts.graph import FirstViewInput


class MainState(TypedDict):
    start: dict[str, Any]


async def first_view(state: MainState) -> dict:
    # 입력 스키마만으로는 검사되지 않는다 — 첫 노드에서 직접(contracts 규칙)
    inp = FirstViewInput.model_validate(state["start"])
    await compose(inp, get_stream_writer())
    return {}


builder = StateGraph(MainState)
builder.add_node("first_view", first_view)
builder.add_edge(START, "first_view")
builder.add_edge("first_view", END)
graph = builder.compile()
