# 설계: notes/intake.md
"""한 줄 받아 적기 — "돌아오는 일요일 교토, 걸어서랑 전철로"를 일정표 칸으로.

Claude는 문장의 **뜻**만 돌려준다(LineReading). 날짜 계산 · 지난 날짜 · 지역 목록 · 이동수단 검사는
서버 코드가 한다 — "AI는 무엇을, 숫자는 서버가".
날짜 계산을 틀려도 형식은 맞아 조용히 깨지기 때문이다(notes/intake.md).
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

# 값은 DB의 allowed_modes와 같다. 자전거는 11/19 제외(일본 자전거 경로 API 없음)
TravelMode = Literal["walk", "transit", "car"]

IntakeField = Literal["area", "date", "modes"]


# ── Claude가 채우는 답안지 (밖에서 들어오는 값이라 Pydantic) ──


# docstring · description은 Claude에게 가는 스키마에 그대로 들어간다(개발 메모는 주석으로).
# 숫자 범위(ge·le)를 걸지 않는다 — 어긋나면 응답 전체가 검증 오류로 버려진다.
# 범위는 서버가 날짜를 계산하며 확인하고, 그 칸만 비운다(intake/service.py).
class DateMeaning(BaseModel):
    """날짜 표현의 뜻. 실제 날짜는 다른 프로그램이 계산한다."""

    kind: Literal["next_weekday", "weekday_of_week", "month_day", "days_from_today"] = Field(
        description=(
            "next_weekday: '일요일', '돌아오는 토요일'처럼 주를 말하지 않은 요일 — "
            "오늘 이후 가장 가까운 그 요일. "
            "weekday_of_week: '이번 주 토요일', '다음 주 일요일'처럼 주를 말한 요일. "
            "month_day: '12월 3일', '3일'처럼 날짜. "
            "days_from_today: '오늘', '내일', '모레', '사흘 뒤'."
        )
    )
    weekday: int | None = Field(
        default=None, description="요일. 0=월 1=화 2=수 3=목 4=금 5=토 6=일"
    )
    week_offset: int | None = Field(
        default=None,
        description="weekday_of_week일 때만. 0=이번 주, 1=다음 주, 2=다다음 주 (주는 월요일 시작)",
    )
    month: int | None = Field(default=None, description="month_day일 때. 말하지 않았으면 null")
    day: int | None = Field(default=None, description="month_day일 때")
    days: int | None = Field(
        default=None, description="days_from_today일 때. 오늘=0, 내일=1, 모레=2"
    )
    phrase: str = Field(description="문장에 나온 날짜 표현 그대로")


class LineReading(BaseModel):
    """Claude가 한 줄을 읽은 결과. 모르는 칸은 비운다."""

    area: str | None = Field(
        description=(
            "주어진 지역 목록 중 하나와 정확히 같은 이름. 목록에 없거나 말하지 않았으면 null"
        )
    )
    area_phrase: str | None = Field(
        description="문장에 나온 지역 표현 그대로(목록에 없어도). 말하지 않았으면 null"
    )
    date: DateMeaning | None = Field(description="날짜를 말하지 않았으면 null")
    modes: list[TravelMode] = Field(
        description="walk=걸어서·도보, transit=전철·지하철·기차, car=렌터카·차·운전. 말한 것만"
    )
    unsupported_modes: list[str] = Field(
        description="지원하지 않는 이동수단을 말했으면 그 표현 그대로(예: 자전거, 버스, 택시)"
    )
    wish: str | None = Field(
        description="하고 싶은 것 · 보고 싶은 것 · 먹고 싶은 것. 문장의 말을 살려 짧게. 없으면 null"
    )


# ── API ──


class ReadLineRequest(BaseModel):
    line: str = Field(min_length=1, max_length=200)


class FieldNote(BaseModel):
    """칸을 비운 이유. 화면이 그 칸 아래에 보여 준다."""

    field: IntakeField
    message: str


class ReadLineResponse(BaseModel):
    area: str | None
    date: date | None
    modes: list[TravelMode]
    wish: str | None
    notes: list[FieldNote]
