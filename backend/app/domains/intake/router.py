# 설계: notes/intake.md
from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import settings
from app.domains.intake import service
from app.domains.intake.clients import AnthropicLineReader, LineReader, LineReaderError
from tabidori_contracts.intake import ReadLineRequest, ReadLineResponse

router = APIRouter(prefix="/api/intake", tags=["intake"])


def get_reader() -> LineReader:
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY가 없어 받아 적을 수 없어요")
    return AnthropicLineReader(settings.anthropic_api_key, settings.intake_model)


def get_today() -> date:
    # 사용자는 한국에서 계획한다. 서버 시계(UTC)로 하면 자정~오전 9시에 '오늘'이 하루 어긋난다
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


@router.post("/read-line", response_model=ReadLineResponse)
async def read_line(
    body: ReadLineRequest,
    reader: Annotated[LineReader, Depends(get_reader)],
    today: Annotated[date, Depends(get_today)],
) -> ReadLineResponse:
    try:
        return await service.read_line(body.line, reader=reader, today=today)
    except LineReaderError as e:
        raise HTTPException(status_code=502, detail="지금은 받아 적을 수 없어요") from e
