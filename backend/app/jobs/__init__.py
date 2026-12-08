"""정리 작업(스케줄러). 웹서버와 따로, 배포에서 cron 이 정해진 시각에 부른다.

uv run python -m app.jobs cleanup   # 오래된 비로그인 일정 지우기
uv run python -m app.jobs backup    # DB 백업 파일 만들기 · 오래된 백업 지우기
uv run python -m app.jobs all       # 둘 다
"""
