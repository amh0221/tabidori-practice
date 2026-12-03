# backend — FastAPI 웹서버

로그인 · 트레이 · 검증 엔진 · SSE 중계 · MCP 서버(`/mcp`). 전체 실행은 저장소 루트의 `docker compose up` ([루트 README](../README.md)).

## 이 폴더만 Docker 없이 돌리기

디버거를 붙이거나 빠르게 고쳐 볼 때.

```bash
docker compose up -d db                     # DB만 컨테이너로
cd backend
# .env 의 DATABASE_URL 은 컨테이너용(@db)이라, 내 컴퓨터에서는 localhost 로 덮어쓴다
export DATABASE_URL=postgresql+psycopg://tabidori:tabidori@localhost:5432/tabidori
uv run alembic upgrade head                 # 표 만들기 · 최신으로 (docker compose up 은 자동)
uv run uvicorn app.main:app --reload --port 8000
```

http://localhost:8000/docs 에서 API를 눌러 볼 수 있습니다. (환경변수가 `.env` 보다 우선합니다)

## 구조

```
app/
├─ domains/<도메인>/   router.py · service.py · repository.py · models.py
├─ mcp/               MCP 서버
├─ core/              설정 · DB 연결 · 공통 오류
├─ openapi_export.py  프론트 타입 생성용 OpenAPI 내보내기
└─ main.py
tests/
```

요청·응답 모양은 이 폴더가 아니라 루트의 `contracts/` 에 정의합니다. 규칙: `.claude/rules/common/backend.md`

## API 채우기 — 빈 칸에서 완성까지

전체 API 는 `/docs` 에 미리 깔려 있다. 요약 앞의 표시로 상태를 구분한다.

| 표시 | 뜻 |
| --- | --- |
| `[구현 전]` | 주소 · 설명만 있다. 부르면 501 |
| `[견본]` | 요청 · 응답 · 오류까지 명세에 채운 예시. 동작은 아직 501 |
| 표시 없음 | 구현 끝 |

### 사람이 쓰는 곳은 두 군데

```
contracts/src/tabidori_contracts/<도메인>.py   ① 모양: 요청 · 응답에 어떤 칸이 있나
backend/app/domains/<도메인>/router.py         ② 주소: 어느 주소에서 그 모양을 쓰나
        ↓ 서버가 읽어서 자동으로
/docs (Swagger) · /openapi.json                 손대지 않는다
        ↓ 명령 한 줄
frontend/src/api/generated/                     손대지 않는다 (프론트 타입)
```

견본은 ①과 ②를 다 채운 모습이다. `contracts/.../tray.py` 와 `domains/tray/router.py` 를 나란히 열어 보면 짝이 보인다.

### 순서 (예: 태그 목록 `GET /api/tags`)

**1. 모양을 정한다** — `contracts/src/tabidori_contracts/<도메인>.py`. 칸마다 `description` 을 쓴다(그대로 `/docs` 에 나온다).

```python
class Tag(BaseModel):
    tag_id: int
    name_ko: str = Field(description="화면에 보이는 이름")
```

**2. 빈 함수에 붙인다** — `backend/app/domains/spots/router.py`

```python
# 전
@router.get("/tags", summary="[구현 전] 태그 목록")
async def list_tags() -> None:
    not_implemented()


# 후
@router.get("/tags", summary="태그 목록", response_model=list[Tag])
async def list_tags() -> list[Tag]:
    return await service.list_tags()  # 로직은 service.py 로
```

- 요약의 `[구현 전]` 을 지우고, `responses` 에서 `NOT_YET`(명세의 501 줄)을 뺀다 — 둘은 같이 움직인다(테스트가 검사)
- 요청 바디가 있으면 함수 인자로 받는다: `async def add_spot(plan_id: UUID, body: AddSpotRequest)`
- 오류는 `responses={409: err("확인 카드 대기 중")}` 로 명세에 적는다

**3. 테스트** — `tests/test_api_stubs.py` 의 `NOT_YET` 목록에서 그 API 를 빼고, 도메인 테스트를 새로 쓴다.

**4. 프론트 타입을 다시 만든다** — 모양이 바뀌었으니 프론트에 알려 준다.

```bash
docker compose exec backend uv run python -m app.openapi_export ../frontend/src/api/generated/openapi.json
docker compose exec frontend npm run gen:api
```

**5. 확인** — http://localhost:8000/docs 새로고침 → 그 API 의 [Try it out].

### Apidog 와 함께 쓸 때

Apidog 가져오기 주소는 `http://localhost:8000/openapi.json` 이다(`/docs` 가 아님).
설계는 Apidog 에서 해도 되지만, **원본은 코드다** — 구현하면서 코드를 고치고 Apidog 는 다시 가져온다.
반대로 Apidog 만 고치면 코드와 어긋난다.

## DB 표 바꾸기 (마이그레이션)

표 모양의 원본은 `app/domains/<도메인>/models.py` 다. 칸을 더하거나 바꾸면 Alembic 지시서를 만든다.

```bash
cd backend
uv run alembic revision --autogenerate -m "plans 에 memo 칸 추가"   # migrations/versions/ 에 파일이 생긴다
# 생긴 파일을 열어 읽어 본다 — 자동으로 못 잡는 것(이름 바꾸기 · 기본 데이터)은 손으로 고친다
uv run alembic upgrade head
uv run alembic check                                                # 모델과 DB 가 같으면 통과
```

새 모델 파일을 만들면 `app/models.py` 에도 한 줄 더한다(Alembic · 테스트가 표 전체를 알아야 해서).

## 테스트용 DB

DB 를 쓰는 테스트는 `TEST_DATABASE_URL` 이 있을 때만 돈다(없으면 건너뜀). 개발 DB 를 지우지 않게 따로 둔다.

```bash
docker compose exec db createdb -U tabidori tabidori_test          # 처음 한 번
export TEST_DATABASE_URL=postgresql+psycopg://tabidori:tabidori@localhost:5432/tabidori_test
uv run pytest -q
```

CI 는 PostgreSQL 18 을 띄워서 항상 DB 테스트까지 돈다.

## 검사

저장소 루트에서 `uv run ruff check .` · `uv run ruff format --check .` · `uv run pytest -q`
