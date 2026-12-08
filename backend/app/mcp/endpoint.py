"""/mcp 창구. 비밀 토큰(MCP_TOKEN)이 맞는 요청만 도구 서버로 넘긴다.

토큰이 비어 있으면 창구를 닫는다(503) — 배포에서 깜빡 열어 두지 않게.
"""

import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.mcp.server import server

PATH = "/mcp"


class McpEndpoint:
    def __init__(self) -> None:
        self._app: ASGIApp | None = None

    @asynccontextmanager
    async def running(self) -> AsyncIterator[None]:
        """웹서버가 켜질 때 도구 서버를 띄운다.
        세션 관리자는 한 번만 돌 수 있어서 켤 때마다 새로 만든다(테스트는 여러 번 켠다)."""
        app = server.streamable_http_app(
            streamable_http_path=PATH,
            # 요청 하나에 응답 하나(JSON). 그래프는 도구를 부르고 결과만 받으면 된다
            stateless_http=True,
            json_response=True,
            # 토큰으로 막으므로 Host 검사는 끈다 — 켜 두면 배포 주소(도메인)가 거절된다
            host="0.0.0.0",
        )
        async with server.session_manager.run():
            self._app = app
            try:
                yield
            finally:
                self._app = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return
        res = self._refuse(dict(scope["headers"]).get(b"authorization", b"").decode())
        if res is None and self._app is None:
            res = JSONResponse({"detail": "도구 서버가 아직 켜지지 않았어요"}, status_code=503)
        if res is not None:
            await res(scope, receive, send)
            return
        assert self._app is not None
        await self._app(scope, receive, send)

    @staticmethod
    def _refuse(authorization: str) -> JSONResponse | None:
        if not settings.mcp_token:
            return JSONResponse(
                {"detail": "MCP_TOKEN 이 없어 도구 창구가 닫혀 있어요"}, status_code=503
            )
        given = authorization.removeprefix("Bearer ").strip()
        if not hmac.compare_digest(given.encode(), settings.mcp_token.encode()):
            return JSONResponse({"detail": "토큰이 맞지 않아요"}, status_code=401)
        return None


endpoint = McpEndpoint()
