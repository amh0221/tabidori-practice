from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # docker compose는 환경변수로 넣어 주고, 컨테이너 밖에서 돌릴 때는 저장소 루트의 .env를 읽는다
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = ""
    cors_origins: str = "http://localhost:5173"

    # 쿠키 서명 비밀키. 비어 있으면 개발용 값으로 서명한다 — 배포에서는 꼭 채운다
    session_secret: str = ""
    # https 로 배포할 때만 true. localhost(http)에서 true 면 브라우저가 쿠키를 버린다
    cookie_secure: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
