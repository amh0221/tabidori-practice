# 생성형 UI 견본 출력

화면 부품 계약(`tabidori_contracts/ui_parts.py`)과 작은 렌더러를 같은 출력으로 검사한다.

| 파일 | 무엇 |
| --- | --- |
| `<장면>-<n>.json` | 11/25 실제 Claude 출력(sonnet 5.5). `raw` 는 Claude 가 쓴 그대로, `messages` 는 SDK 가 바꾼 A2UI 메시지 |
| `<장면>-<날짜(-시각)>-<생각>-<n>.json` | `agent/scripts/measure_first_view.py` 가 받은 출력. `measure` 에 첫 부품 · 끝 시간 · 토큰 · 문제. 문제가 있던 출력도 지우지 않는다(테스트가 따로 본다) |
| `hand-no-date.json` | 손으로 쓴 예시 |
| `data.json` | 서버가 채우는 데이터 모델 — 스팟 정보와 장면별 사실(가짜) |

장면: `no-date`(날짜 없음) · `date-rain`(그날 비, 잇포도 휴무) · `area-only`(지역만).

검사하는 곳: `backend/tests/test_ui_parts.py`, `agent/tests/test_first_view.py`(raw 를 SDK 로 다시 읽기), `frontend/src/catalog/fixtures.test.tsx`, 눈으로는 개발 서버 `?parts`.
실제 출력은 지우지 않는다 — 카탈로그를 바꿨을 때 예전 출력이 어떻게 되는지 보는 기준이다.
