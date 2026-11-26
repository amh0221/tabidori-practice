"""아직 구현하지 않은 API 의 자리.

API 목록을 `/docs`(Swagger)에 먼저 올려 두고 하나씩 채운다. 채울 때는
① 요약의 [구현 전] · [견본] 표시를 지우고 ② `not_implemented()` 를 실제 로직으로 바꾸고
③ `responses` 에서 `NOT_YET` 을 뺀다. 요청 · 응답 모델은 `tabidori_contracts` 에 둔다.
"""

from typing import Any, NoReturn

from fastapi import HTTPException, status

from tabidori_contracts.common import ErrorResponse

NOT_YET: dict[int | str, dict[str, Any]] = {
    status.HTTP_501_NOT_IMPLEMENTED: {"model": ErrorResponse, "description": "아직 구현 전"}
}


def not_implemented() -> NoReturn:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "아직 구현 전이에요")


def err(description: str) -> dict[str, Any]:
    """오류 응답 한 줄을 명세에 적는다. `responses={409: err("…")}`"""
    return {"model": ErrorResponse, "description": description}
