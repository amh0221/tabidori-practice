# 설계: notes/intake.md
"""한 줄 받아 적기. Claude가 돌려준 뜻(LineReading)을 검사하고 날짜를 계산한다.

Claude는 날짜를 계산하지 않는다 — 계산은 여기서 하고 테스트로 보장한다(설계노트 2부 6-24절 1번).
"""

from datetime import date, timedelta

from app.core.korean import josa
from app.domains.areas.service import list_area_names
from app.domains.intake.clients import LineReader
from tabidori_contracts.intake import (
    DateMeaning,
    FieldNote,
    LineReading,
    ReadLineResponse,
)


def resolve_date(meaning: DateMeaning, today: date) -> tuple[date | None, str | None]:
    """뜻 → 실제 날짜. 못 정하면 (None, 이유)."""
    phrase = meaning.phrase
    target: date | None = None

    if meaning.kind == "next_weekday":
        if meaning.weekday is None or not 0 <= meaning.weekday <= 6:
            return None, f"'{phrase}'의 요일을 알아듣지 못했어요"
        # 오늘이 그 요일이면 다음 주 그 요일 — "일요일"을 일요일에 말하면 보통 다음 일요일이다
        ahead = (meaning.weekday - today.weekday()) % 7 or 7
        target = today + timedelta(days=ahead)

    elif meaning.kind == "weekday_of_week":
        if meaning.weekday is None or not 0 <= meaning.weekday <= 6:
            return None, f"'{phrase}'의 요일을 알아듣지 못했어요"
        if meaning.week_offset is None or not 0 <= meaning.week_offset <= 8:
            return None, f"'{phrase}'{josa(phrase, '이', '가')} 몇 주 뒤인지 알아듣지 못했어요"
        monday = today - timedelta(days=today.weekday())  # 주는 월요일 시작
        target = monday + timedelta(weeks=meaning.week_offset, days=meaning.weekday)

    elif meaning.kind == "month_day":
        if meaning.day is None:
            return None, f"'{phrase}'의 날짜를 알아듣지 못했어요"
        month = meaning.month or today.month  # "3일"처럼 달을 말하지 않으면 이번 달
        try:
            target = date(today.year, month, meaning.day)
            # 이미 지났으면 내년 — 단, 달을 말하지 않은 "3일"은 다음 달로 본다
            if target < today:
                if meaning.month is None:
                    nxt = date(today.year + (month == 12), month % 12 + 1, 1)
                    target = nxt.replace(day=meaning.day)
                else:
                    target = target.replace(year=today.year + 1)
        except ValueError:
            return None, f"'{phrase}'{josa(phrase, '은', '는')} 없는 날짜예요"

    elif meaning.kind == "days_from_today":
        if meaning.days is None or not 0 <= meaning.days <= 365:
            return None, f"'{phrase}'{josa(phrase, '이', '가')} 며칠 뒤인지 알아듣지 못했어요"
        target = today + timedelta(days=meaning.days)

    if target is None:
        return None, f"'{phrase}'{josa(phrase, '을', '를')} 날짜로 바꾸지 못했어요"
    if target < today:
        return None, f"'{phrase}'({target.month}월 {target.day}일)은 이미 지났어요"
    return target, None


def to_response(reading: LineReading, *, today: date, areas: list[str]) -> ReadLineResponse:
    notes: list[FieldNote] = []

    area = reading.area if reading.area in areas else None
    if area is None and (reading.area or reading.area_phrase):
        said = reading.area_phrase or reading.area
        notes.append(
            FieldNote(
                field="area",
                message=(
                    f"'{said}'{josa(said, '은', '는')} 아직 준비 중이에요. "
                    f"지금은 {' · '.join(areas)}만 돼요"
                ),
            )
        )

    when = None
    if reading.date is not None:
        when, why = resolve_date(reading.date, today)
        if why:
            notes.append(FieldNote(field="date", message=why))

    # 같은 수단을 두 번 말해도 한 번만, 순서는 화면 버튼 순서
    order = ("walk", "transit", "car")
    modes = [m for m in order if m in reading.modes]
    if reading.unsupported_modes:
        said = ", ".join(reading.unsupported_modes)
        notes.append(
            FieldNote(
                field="modes",
                message=(
                    f"{said}{josa(said, '은', '는')} 지원하지 않아요. "
                    "도보 · 전철 · 렌터카 중에서 골라 주세요"
                ),
            )
        )

    wish = reading.wish.strip() if reading.wish and reading.wish.strip() else None
    return ReadLineResponse(area=area, date=when, modes=modes, wish=wish, notes=notes)


async def read_line(line: str, *, reader: LineReader, today: date) -> ReadLineResponse:
    areas = list_area_names()
    reading = await reader.read(line, today=today, areas=areas)
    return to_response(reading, today=today, areas=areas)
