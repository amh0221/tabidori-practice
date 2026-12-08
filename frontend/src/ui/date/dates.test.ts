import { describe, expect, it } from 'vitest'
import { formatKoreanDate, fromIso, startOfToday, toIso, upcomingSunday } from './dates'

describe('날짜', () => {
  it('요일까지 붙여 보여 준다 — 시간대와 무관하게 같은 날', () => {
    expect(formatKoreanDate('2026-11-29', 2026)).toBe('11월 29일 일요일')
  })

  it('올해가 아니면 연도를 붙인다 — 지난 날짜를 내년으로 읽은 경우', () => {
    expect(formatKoreanDate('2027-11-01', 2026)).toBe('2027년 11월 1일 월요일')
    expect(formatKoreanDate('2027-01-03', 2026)).toBe('2027년 1월 3일 일요일')
  })

  it('문자열 ↔ 날짜를 하루도 밀리지 않고 오간다', () => {
    expect(toIso(fromIso('2026-12-31'))).toBe('2026-12-31')
    expect(toIso(new Date(2027, 0, 5))).toBe('2027-01-05')
  })

  it('다가오는 일요일 — 오늘이 일요일이면 다음 주, 달 · 해를 넘긴다', () => {
    expect(toIso(upcomingSunday(new Date(2026, 10, 23)))).toBe('2026-11-29') // 월
    expect(toIso(upcomingSunday(new Date(2026, 10, 29)))).toBe('2026-12-06') // 일
    expect(toIso(upcomingSunday(new Date(2026, 11, 31)))).toBe('2027-01-03') // 목
  })

  it('오늘은 시각을 버린다', () => {
    expect(startOfToday(new Date(2026, 10, 23, 18, 30)).getHours()).toBe(0)
  })
})
