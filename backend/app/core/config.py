from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # docker compose는 환경변수로 넣어 주고, 컨테이너 밖에서 돌릴 때는 저장소 루트의 .env를 읽는다
    # env_ignore_empty: .env.example을 복사한 "INTAKE_MODEL=" 같은 빈 값이 코드 기본값을 지우지 않게
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), extra="ignore", env_ignore_empty=True
    )

    database_url: str = ""
    cors_origins: str = "http://localhost:5173"

    anthropic_api_key: str = ""
    # 한 줄 받아 적기 모델. CHAT_MODEL과 따로 바꿀 수 있게 나눠 둔다
    intake_model: str = "claude-sonnet-5-5"

    # 에이전트 서버(LangGraph). docker compose 는 http://agent:2024 를 넣어 준다
    agent_url: str = "http://localhost:2024"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
