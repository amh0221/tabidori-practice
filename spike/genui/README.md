# 생성형 UI 스파이크 (11/25)

결정과 근거: `.claude/rules/notes/generative-ui.md`

| 파일 | 무엇 |
| --- | --- |
| `scenarios.py` | 가짜 스팟 · 사실(휴무 · 비)과 세 입력 |
| `catalog_a2ui.py` | A · C 안의 카탈로그(Pydantic → A2UI 1.0) |
| `schema_own.py` | B 안의 자체 스키마 |
| `run_compare.py` | 같은 입력을 두 형식으로 Claude 에게 조립시키고 시간 · 유효성 · 부품을 기록 |
| `results/` | 11/25 실행 결과(sonnet 5.5, 2회) |

다시 돌리기(저장소 루트, `.env` 의 키를 쓴다):

```bash
uv run --no-project spike/genui/run_compare.py 2
```

화면 비교는 개발 서버에서 `http://localhost:5173/?spike=genui` — 결과를 `frontend/src/spike/genui/fixtures/` 로 복사해 쓴다.
