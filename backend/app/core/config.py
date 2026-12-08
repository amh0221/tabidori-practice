from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # docker compose는 환경변수로 넣어 주고, 컨테이너 밖에서 돌릴 때는 저장소 루트의 .env를 읽는다
    # env_ignore_empty: .env.example을 복사한 "INTAKE_MODEL=" 같은 빈 값이 코드 기본값을 지우지 않게
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), extra="ignore", env_ignore_empty=True
    )

    database_url: str = ""
    # DB 백업(python -m app.jobs backup). 백업 파일을 둘 폴더 · 보관 일수 · pg_dump 위치
    # Windows 는 PATH 에 없으면 전체 경로(예: C:/Program Files/PostgreSQL/18/bin/pg_dump.exe)
    backup_dir: str = "backups"
    backup_keep_days: int = 7
    pg_dump_path: str = "pg_dump"
    cors_origins: str = "http://localhost:5173"

    anthropic_api_key: str = ""
    # 한 줄 받아 적기 모델. CHAT_MODEL과 따로 바꿀 수 있게 나눠 둔다
    intake_model: str = "claude-sonnet-5-5"

    # 에이전트 서버(LangGraph). docker compose 는 http://agent:2024 를 넣어 준다
    agent_url: str = "http://localhost:2024"

    # 쿠키 서명 비밀키. 비어 있으면 개발용 값으로 서명한다 — 배포에서는 꼭 채운다
    session_secret: str = ""
    # https 로 배포할 때만 true. localhost(http)에서 true 면 브라우저가 쿠키를 버린다
    cookie_secure: bool = False

    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    # (배포) Google 에 등록한 리디렉션 URI 를 그대로. 비우면 요청 주소로 만든다
    # — 프록시 뒤에서는 http · 내부 주소가 나오므로 배포에서는 꼭 채운다
    google_oauth_redirect_uri: str = ""
    # 로그인이 끝나면 돌아갈 화면 주소. 비우면 cors_origins 의 첫 주소
    frontend_url: str = ""

    # 서버에서 부르는 Google Maps Platform 키(장소 검색). 비어 있으면 검색이 503
    google_maps_server_key: str = ""
    # 장소 검색은 부를 때마다 요금이 나간다 — 한 사람 1분 · 서버 전체 하루 상한
    places_per_minute: int = 10
    places_daily_limit: int = 300

    # 검증할 때 이동시간 · 날씨. 끄거나 키가 없으면 직선거리 어림값으로 계산한다
    use_routes_api: bool = True
    rapidapi_key: str = ""
    use_navitime: bool = True
    navitime_max_calls: int = 60  # 하루(한국 날짜) 호출 상한
    open_meteo_url: str = "https://api.open-meteo.com/v1/forecast"

    # demo = Claude 를 부르지 않고 시연용 결과 (임시휴무 확인)
    loopa_mode: str = ""
    # Agent Server 가 임시휴무 결과를 보낼 때 붙이는 비밀 토큰
    webhook_token: str = ""
    # 그래프가 /mcp 를 부를 때 쓰는 비밀 토큰. 비어 있으면 /mcp 가 닫힌다(503)
    mcp_token: str = ""
    # 실시간 알림(SSE) 한 번 연결의 최대 길이 · 확인 간격(초). 브라우저는 끊기면 다시 연결한다
    events_max_seconds: int = 300
    events_poll_seconds: float = 2.0

    @model_validator(mode="after")
    def _secret_required_on_https(self) -> "Settings":
        # 개발용 키는 저장소에 공개돼 있다 — 배포(https)에서 비밀키를 깜빡하면 켜지지 않게 한다
        if self.cookie_secure and not self.session_secret:
            raise ValueError("COOKIE_SECURE=true 인데 SESSION_SECRET 이 비어 있어요")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def frontend_home(self) -> str:
        return self.frontend_url or (self.cors_origin_list or ["http://localhost:5173"])[0]


settings = Settings()
