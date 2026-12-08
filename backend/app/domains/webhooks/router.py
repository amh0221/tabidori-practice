import hmac
from typing import Annotated

from fastapi import APIRouter, Header

from app.core.config import settings
from app.core.db import DbSession
from app.core.errors import Unauthorized
from app.core.stub import err
from app.domains.closure import service as closure_service
from tabidori_contracts.loop_a import LoopAWebhook

router = APIRouter(prefix="/api/webhooks", tags=["서버끼리"])


@router.post(
    "/loop-a",
    summary="임시휴무 확인 결과 받기",
    status_code=204,
    responses={401: err("토큰이 틀림")},
)
def loop_a_done(
    body: LoopAWebhook,
    db: DbSession,
    x_webhook_token: Annotated[str, Header(description="Agent Server 와 나눈 비밀 토큰")],
) -> None:
    """Agent Server 가 확인을 끝내고 결과를 보내는 곳. 브라우저는 부르지 않는다.
    토큰을 확인하고, 같은 실행 결과는 장부에 한 번만 적는다(덮어쓰기)."""
    if not settings.webhook_token or not hmac.compare_digest(
        x_webhook_token, settings.webhook_token
    ):
        raise Unauthorized("토큰이 틀렸어요")
    closure_service.save_webhook(db, body)
