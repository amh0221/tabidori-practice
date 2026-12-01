---
name: ui-part
description: 생성형 UI 카탈로그에 화면 부품을 새로 추가하거나 기존 부품의 props를 바꿀 때 사용한다. 스키마·컴포넌트·견본·등록을 한 번에 맞춘다. "부품 추가", "카탈로그에 넣어줘", "새 카드 만들어줘", "ui part" 같은 요청이 트리거다.
---

# 화면 부품 추가

생성형 UI에서 Claude는 **카탈로그에 등록된 부품만** 골라 배치한다(A2UI 1.0 형식). 부품 하나는 네 곳이 함께 맞아야 동작한다. 하나라도 빠지면 테스트나 타입 검사가 멈춘다.

## 네 곳

| # | 위치 | 무엇 |
| --- | --- | --- |
| 1 | `contracts/src/tabidori_contracts/ui_parts.py` | `ComponentCommon` 을 잇는 Pydantic 모델 + `PART_MODELS` · `UiComponent` 에 한 줄씩. 각 칸의 `Field(description=...)` 이 Claude가 읽는 설명이 된다 |
| 2 | `frontend/src/catalog/<PartName>/<PartName>.tsx` | 컴포넌트. 값을 받아 그리기만 한다. 가까운 부품끼리는 한 폴더에 둬도 된다(`Layout/` · `Notices/`) |
| 3 | `frontend/src/catalog/registry.tsx` | 등록표에 한 줄. props 는 에이전트 출력이라 **타입을 믿지 않고 값으로 좁힌다**(`str()` · `strs()`) |
| 4 | `frontend/src/features/parts-gallery/PartsGallery.tsx` | 갤러리 `CASES` 에 **상태마다 하나씩**(평소 · 빈 값 · 긴 글 · 위반 · 사실 없음) |

## 순서

1. **이 부품이 꼭 필요한가 먼저 묻는다.** 기존 부품의 칸 하나로 되면 새로 만들지 않는다 — 부품이 늘면 Claude가 고를 선택지가 늘어 실수가 는다.
2. 1번 모델을 쓴다.
   - 값의 종류는 `Text`(글자 · `{"@path"}`) · `EventAction`(이벤트) · 고정 목록만. A2UI 의 함수 호출은 렌더러가 못 그린다.
   - 사실(휴무 · 날씨 · 이동시간 · 위반)은 **Claude 가 쓰는 칸으로 두지 않는다.** 서버가 데이터 모델(`SurfaceData`)에 넣고 부품이 읽는다. 문장이 필요하면 코드가 만드는 부품으로(`ClosureNotice` 처럼).
3. 프론트 타입을 다시 만든다(`CLAUDE.md` 실행 · 검증 명령 표의 "약속 바꾼 뒤"). 등록표가 새 이름을 요구하며 타입 검사가 멈추면 정상이다.
4. 2 · 3 · 4번을 만든다. 색 · 간격 · 동작 시간은 `styles/tokens.css` 변수만. 빨강은 휴무 · 위반 + ⚠ 전용.
5. 테스트: 깨진 출력이 막히는지 `backend/tests/test_ui_parts.py` 에, 그려지는 모양 · 이벤트는 `frontend/src/catalog/registry.test.tsx` 에.
6. 개발 서버 `?parts` 에서 모든 상태를 눈으로 본다.

## 하지 않을 것

- 부품 안에서 API를 부르지 않는다.
- 스키마 없이 프론트에만 부품을 만들지 않는다 — 에이전트가 쓸 수 없다(등록표 테스트가 막는다).
- `contracts/fixtures/genui/` 의 실제 출력을 고쳐서 테스트를 통과시키지 않는다. 카탈로그가 바뀌어 예전 출력이 깨지면 그건 알려야 할 변화다.
