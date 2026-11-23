# 설계: notes/intake.md
import logging
from datetime import date, datetime
from functools import cache
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import settings
from app.domains.intake import service
from app.domains.intake.clients import AnthropicLineReader, LineReader, LineReaderError
from tabidori_contracts.intake import ReadLineRequest, ReadLineResponse

router = APIRouter(prefix="/api/intake", tags=["intake"])
log = logging.getLogger(__name__)


@cache
def _reader_for(api_key: str, model: str) -> AnthropicLineReader:
    # 클라이언트 안에 연결 풀이 있다. 요청마다 만들면 닫히지 않은 채 쌓이고 연결도 재사용하지 못한다
    return AnthropicLineReader(api_key, model)


def get_reader() -> LineReader:
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY가 없어 받아 적을 수 없어요")
    return _reader_for(settings.anthropic_api_key, settings.intake_model)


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
        # 화면에는 짧은 문구만 간다. 원인(키 · 타임아웃 · 응답 형식)은 여기 로그로 남긴다
        log.warning("한 줄 받아 적기 실패: %s", e, exc_info=e.__cause__)
        raise HTTPException(status_code=502, detail="지금은 받아 적을 수 없어요") from e
