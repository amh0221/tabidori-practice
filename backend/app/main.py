from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import app.models  # noqa: F401 — 표 모델을 전부 등록한다. 빠지면 외래키가 가리키는 표(users)를 못 찾는다
from app.core.config import settings
from app.core.errors import AppError
from app.domains.admin.router import router as admin_router
from app.domains.areas.router import router as areas_router
from app.domains.auth.router import router as auth_router
from app.domains.chat.router import router as chat_router
from app.domains.closure.router import router as closure_router
from app.domains.health.router import router as health_router
from app.domains.intake.router import router as intake_router
from app.domains.me.router import router as me_router
from app.domains.plans.router import router as plans_router
from app.domains.spots.router import router as spots_router
from app.domains.tray.router import router as tray_router
from app.domains.verify.router import router as verify_router
from app.domains.webhooks.router import router as webhooks_router
from app.mcp.endpoint import PATH as MCP_PATH
from app.mcp.endpoint import endpoint as mcp_endpoint

# /docs 에 나오는 묶음의 순서와 설명. 사용자가 거치는 순서대로 둔다
OPENAPI_TAGS = [
    {"name": "areas", "description": "시작 화면 — 고를 수 있는 여행 지역"},
    {"name": "intake", "description": "시작 화면 — 한 줄을 일정표 칸으로 받아 적기"},
    {"name": "일정", "description": "일정 하나 = 채팅 스레드 하나"},
    {"name": "트레이", "description": "담은 스팟. 바꾸는 API 는 모두 같은 편집 함수를 거친다"},
    {"name": "스팟 찾기"},
    {
        "name": "임시휴무 확인",
        "description": "그날의 공식 공지를 읽어 예외 휴관 · 특별 개관을 판정(Loop A)",
    },
    {"name": "채팅 · 생성형 UI"},
    {"name": "검증 · 확정"},
    {"name": "로그인"},
    {"name": "계정 · 마이페이지"},
    {"name": "관리자", "description": "role = admin 만"},
    {"name": "서버끼리", "description": "브라우저가 부르지 않는다"},
    {"name": "health"},
]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # MCP 도구 서버를 웹서버와 같이 켜고 끈다
    async with mcp_endpoint.running():
        yield


app = FastAPI(
    title="Tabidori API",
    description=(
        "[구현 전] = 자리만 있는 API · [견본] = 요청 · 응답 · 오류까지 채운 예시(동작은 아직 501)."
    ),
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError) -> JSONResponse:
    # 서비스가 던진 오류를 상태 코드 + {"detail": "..."} 로 바꾼다
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 한 줄에 하나 — 다른 브랜치에서 라우터를 더해도 줄 단위로 합쳐지게
app.include_router(health_router)
app.include_router(areas_router)
app.include_router(intake_router)
app.include_router(plans_router)
app.include_router(tray_router)
app.include_router(spots_router)
app.include_router(closure_router)
app.include_router(chat_router)
app.include_router(verify_router)
app.include_router(auth_router)
app.include_router(me_router)
app.include_router(admin_router)
app.include_router(webhooks_router)
# 그래프가 부르는 MCP 도구 창구. 화면 API 가 아니라 /docs 에는 싣지 않는다
app.add_route(MCP_PATH, mcp_endpoint, include_in_schema=False)
