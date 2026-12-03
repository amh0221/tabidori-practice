"""쿠키 값에 서버만 아는 도장(HMAC)을 찍고 확인한다. 쿠키를 지어내 남의 일정을 열 수 없게."""

import base64
import hashlib
import hmac

from app.core.config import settings

_DEV_SECRET = "dev-only-secret-change-me"


def _key(purpose: str) -> bytes:
    # 용도마다 다른 키 — 익명 쿠키 값을 로그인 쿠키 자리에 넣어도 통과하지 않게
    return hashlib.sha256(f"{settings.session_secret or _DEV_SECRET}:{purpose}".encode()).digest()


def sign(value: str, purpose: str) -> str:
    mac = hmac.new(_key(purpose), value.encode(), hashlib.sha256).digest()
    return f"{value}.{base64.urlsafe_b64encode(mac[:18]).decode()}"


def unsign(signed: str | None, purpose: str) -> str | None:
    """도장이 맞으면 원래 값, 아니면 None."""
    if not signed or "." not in signed:
        return None
    value, _, _ = signed.rpartition(".")
    return value if hmac.compare_digest(sign(value, purpose), signed) else None
