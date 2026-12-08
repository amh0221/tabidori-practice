# backend·agent 공용 개발 이미지. 코드는 이미지에 넣지 않고 docker compose가 저장소를 통째로 연결한다.
# uv 공식 이미지(파이썬 3.12 포함) — 팀원 PC에 파이썬 버전이 달라도 컨테이너 안은 같다
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# 가상환경을 저장소 폴더 밖(/opt/venv)에 둔다.
# 저장소 안(.venv)에 만들면 Mac 폴더에 Linux용 파일이 섞이고, 연결된 폴더가 가상환경을 덮어쓴다
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

# DB 백업(python -m app.jobs backup)용 pg_dump. pg_dump 는 자기보다 새 DB 서버를 거절해서
# DB(postgres:18)와 같은 18 이 필요하다 — bookworm 기본 저장소는 15 라 PostgreSQL 공식 저장소(PGDG)에서 받는다
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
        https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && rm -rf /var/lib/apt/lists/*
