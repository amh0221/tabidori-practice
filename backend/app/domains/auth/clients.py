"""Google 로그인(OAuth 2.0). 테스트에서는 get_google_client 를 가짜로 바꾼다."""

from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.core.config import settings


class GoogleLoginError(Exception):
    """코드 만료 · 재사용 · Google 장애 — 화면으로 돌려보내 다시 시도하게 한다."""


@dataclass
class GoogleAccount:
    sub: str
    email: str


class GoogleOAuthClient:
    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

    def __init__(
        self, client_id: str, client_secret: str, transport: httpx.BaseTransport | None = None
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self._http = httpx.Client(timeout=10, transport=transport)

    @property
    def enabled(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def login_url(self, redirect_uri: str, state: str) -> str:
        query = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "prompt": "select_account",
        }
        return f"{self.AUTH_URL}?{urlencode(query)}"

    def account(self, code: str, redirect_uri: str) -> GoogleAccount:
        try:
            token = self._http.post(
                self.TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token.raise_for_status()
            info = self._http.get(
                self.USERINFO_URL,
                headers={"Authorization": f"Bearer {token.json()['access_token']}"},
            )
            info.raise_for_status()
            data = info.json()
            return GoogleAccount(sub=data["sub"], email=data["email"])
        except (httpx.HTTPError, ValueError, KeyError) as e:
            # 코드 만료(invalid_grant) · 재사용 · 타임아웃 · 이상한 응답
            raise GoogleLoginError(str(e)) from e


def get_google_client() -> GoogleOAuthClient:
    return GoogleOAuthClient(settings.google_oauth_client_id, settings.google_oauth_client_secret)
