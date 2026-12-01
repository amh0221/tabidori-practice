# agent — LangGraph 그래프

채팅 어드바이저 · Loop A(임시휴무 확인). 전체 실행은 저장소 루트의 `docker compose up` ([루트 README](../README.md)).

## 이 폴더만 Docker 없이 돌리기

```bash
cd agent
uv run langgraph dev        # http://localhost:2024 · 브라우저에 LangGraph Studio 가 열림
```

`langgraph dev` 는 메모리에만 저장합니다 — 껐다 켜면 스레드·대화가 사라집니다. 실제 서버와 같은 구성(Postgres·Redis 포함)으로 시험할 때는 `uv run langgraph up` (Docker 필요, `LANGSMITH_API_KEY` 필요).

## 그래프 추가

1. `src/agent/<이름>.py` 에 그래프를 만들고 `graph = builder.compile()` 로 내보낸다
2. `langgraph.json` 의 `graphs` 에 `"<이름>": "./src/agent/<이름>.py:graph"` 추가
3. 그래프 파일 안에서 다른 모듈은 `from agent.<모듈> import` 로 가져온다(agent 는 설치된 패키지다)

지금 그래프: `main` — 일정 하나 = 스레드 하나. 착지 직후 첫 화면(`first_view`)만 있다.

## 첫 화면 실측 (Claude 를 실제로 부른다)

```bash
docker compose run --rm agent uv run python scripts/measure_first_view.py 2                 # 기본 between_tools
docker compose run --rm agent uv run python scripts/measure_first_view.py 2 between_tools,adaptive
```

세 장면 × 반복. 받은 출력은 `contracts/fixtures/genui/` 에 견본으로 쌓인다(문제가 있던 출력도 남긴다).

그래프 상태는 TypedDict, 밖과 주고받는 값은 `contracts/` 의 Pydantic 모델로 받는 쪽에서 검사합니다. 규칙: `.claude/rules/common/contracts.md`
