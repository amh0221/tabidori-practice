"""에이전트 서버(LangGraph Agent Server) 창구. SDK 를 부르는 곳은 여기 하나다."""

from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from langgraph_sdk import get_client
from langgraph_sdk.errors import ConflictError, NotFoundError
from langgraph_sdk.schema import ThreadStatus

from tabidori_contracts.graph import FirstViewInput, TraySpot


class AgentRunError(Exception):
    """그래프 실행이 실패했다."""


class AgentGateway:
    def __init__(self, url: str) -> None:
        self._client = get_client(url=url)

    async def claim_thread(self, plan_id: UUID) -> bool:
        """일정의 스레드를 만든다. 이미 있으면 False — 동시에 두 번 눌러도 하나만 이긴다."""
        try:
            await self._client.threads.create(thread_id=str(plan_id), if_exists="raise")
        except ConflictError:
            return False
        return True

    async def release_thread(self, plan_id: UUID) -> None:
        """첫 화면이 실패하면 스레드를 지워 다시 시작할 수 있게 한다."""
        try:
            await self._client.threads.delete(str(plan_id))
        except NotFoundError:
            pass

    async def thread_status(self, plan_id: UUID) -> ThreadStatus | None:
        """스레드 상태. 없으면 None — 아직 착지(chat/start)하지 않은 일정."""
        try:
            thread = await self._client.threads.get(str(plan_id))
        except NotFoundError:
            return None
        return thread["status"]

    async def first_view(self, plan_id: UUID, start: FirstViewInput) -> AsyncIterator[Any]:
        """메인 그래프를 첫 화면으로 실행한다."""
        async for data in self._run(plan_id, {"start": start.model_dump(mode="json")}):
            yield data

    async def reply(
        self, plan_id: UUID, text: str, tray: list[TraySpot] | None = None
    ) -> AsyncIterator[Any]:
        """사용자 말 하나를 대화에 더해 메인 그래프를 답장으로 실행한다.

        트레이는 대화 기록에 넣지 않고 이번 실행의 상황으로만 준다.
        기록에 쌓이면 옛 트레이와 섞인다.
        """
        graph_input = {
            "messages": [{"role": "user", "content": text}],
            "tray": [t.model_dump() for t in tray or []],
        }
        async for data in self._run(plan_id, graph_input):
            yield data

    async def _run(self, plan_id: UUID, graph_input: dict[str, Any]) -> AsyncIterator[Any]:
        """custom 조각을 받는 대로 넘긴다. 실행 중에 또 오면 플랫폼이 거절한다(reject)."""
        async for part in self._client.runs.stream(
            str(plan_id),
            "main",
            input=graph_input,
            stream_mode="custom",
            multitask_strategy="reject",
        ):
            if part.event == "error":
                raise AgentRunError(str(part.data))
            if part.event == "custom":
                yield part.data
