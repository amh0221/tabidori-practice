"""메인 그래프 — 일정 하나 = 스레드 하나.

착지 때 첫 화면을 짜고, 그 뒤로는 답장마다 대화를 이어 간다.
"""

from typing import Annotated, Any, Literal, NotRequired, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from agent import first_view, reply
from tabidori_contracts.graph import FirstViewInput, TraySpot


class MainState(TypedDict):
    # 착지 때 웹서버가 넘긴 일정 · 후보 · 사실. 답장도 이걸 상황으로 쓴다
    start: NotRequired[dict[str, Any]]
    # 첫 화면부터의 대화. 답장은 사용자 말 하나를 여기에 더해 들어온다
    messages: Annotated[list[AnyMessage], add_messages]
    # 지금 트레이(담은 순서). 답장마다 웹서버가 새로 넣는다 — 대화 기록에는 남기지 않는다
    tray: NotRequired[list[dict[str, Any]]]


def _said(raw: str) -> AIMessage:
    # 빈 답을 기록하면 다음 요청에서 Claude API 가 빈 차례를 거절한다
    return AIMessage(raw if raw.strip() else "(말 없이 끝냄)")


async def first(state: MainState) -> dict:
    # 입력 스키마만으로는 검사되지 않는다 — 첫 노드에서 직접(contracts 규칙)
    inp = FirstViewInput.model_validate(state["start"])
    raw = await first_view.compose(inp, get_stream_writer())
    # 첫 화면도 대화로 남긴다 — 다음 답장이 상황과 처음 보여 준 화면을 알아야 해서
    return {"messages": [HumanMessage(first_view.user_message(inp)), _said(raw)]}


async def answer(state: MainState) -> dict:
    tray = [TraySpot.model_validate(t) for t in state.get("tray", [])]
    raw = await reply.compose(state["messages"], get_stream_writer(), tray=tray)
    return {"messages": [_said(raw)]}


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
