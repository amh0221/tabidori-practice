"""에이전트 서버(LangGraph Agent Server) 창구. SDK 를 부르는 곳은 여기 하나다."""

from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from langgraph_sdk import get_client
from langgraph_sdk.errors import ConflictError, NotFoundError

from tabidori_contracts.graph import FirstViewInput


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

    async def first_view(self, plan_id: UUID, start: FirstViewInput) -> AsyncIterator[Any]:
        """메인 그래프를 실행하고 custom 조각을 받는 대로 넘긴다."""
        async for part in self._client.runs.stream(
            str(plan_id),
            "main",
            input={"start": start.model_dump(mode="json")},
            stream_mode="custom",
        ):
            if part.event == "error":
                raise AgentRunError(str(part.data))
            if part.event == "custom":
                yield part.data
