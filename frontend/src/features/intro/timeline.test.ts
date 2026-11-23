import { describe, expect, it } from 'vitest'
import { landingArea, landingCamera } from './areas'
import { dropEditedNotes, formatKoreanDate, fromReading, hasAnyField } from './oneLine'
import { LAUNCH_TIMELINE, LAUNCH_TOTAL_MS, PHASES, reached, reachedClasses } from './timeline'

describe('시작 연출 타임라인', () => {
  it('[접어서 날리기]부터 끝까지 4초 이내 (6-25절)', () => {
    expect(LAUNCH_TOTAL_MS).toBeLessThanOrEqual(4000)
  })

  it('단계 시각이 순서대로 늘어난다', () => {
    const times = LAUNCH_TIMELINE.map(([, t]) => t)
    expect([...times].sort((a, b) => a - b)).toEqual(times)
    const order = LAUNCH_TIMELINE.map(([p]) => PHASES.indexOf(p))
    expect([...order].sort((a, b) => a - b)).toEqual(order)
  })

  it('도달한 단계 클래스는 지나온 단계를 모두 포함한다', () => {
    expect(reached('dive', 'fly')).toBe(true)
    expect(reached('fly', 'dive')).toBe(false)
    expect(reachedClasses('plane').split(' ')).toEqual([
      'at-write',
      'at-filled',
      'at-fold',
      'at-plane',
    ])
  })
})

describe('한 줄 → 칸 채우기 (서버 응답 → 칸)', () => {
  it('날짜는 요일까지 붙여 보여 준다 — 시간대와 무관하게 같은 날', () => {
    expect(formatKoreanDate('2026-11-29', 2026)).toBe('11월 29일 일요일')
  })

  it('올해가 아니면 연도를 붙인다 — 지난 날짜를 내년으로 읽은 경우', () => {
    expect(formatKoreanDate('2027-11-01', 2026)).toBe('2027년 11월 1일 월요일')
    expect(formatKoreanDate('2027-01-03', 2026)).toBe('2027년 1월 3일 일요일')
  })

  it('비운 칸은 빈 글자, 이유는 칸별로 하나', () => {
    const { trip, notes } = fromReading(
      {
        area: null,
        date: '2026-11-29',
        modes: ['walk'],
        wish: null,
        notes: [
          { field: 'area', message: '삿포로는 준비 중' },
          { field: 'area', message: '두 번째는 무시' },
        ],
      },
      2026,
    )
    expect(trip).toEqual({
      where: '',
      when: '11월 29일 일요일',
      date: '2026-11-29',
      modes: ['walk'],
      wish: '',
    })
    expect(notes).toEqual({ area: '삿포로는 준비 중' })
  })

  it('칸에 하나라도 써 있으면 받아 적기를 건너뛴다', () => {
    const empty = { where: '', when: '', date: null, modes: [], wish: '' }
    expect(hasAnyField(empty)).toBe(false)
    expect(hasAnyField({ ...empty, modes: ['car'] })).toBe(true)
  })
})

describe('고친 칸의 메모 지우기', () => {
  const before = { where: '', when: '11월 29일 일요일', date: '2026-11-29', modes: [], wish: '' }
  const notes = { area: '준비 중', modes: '자전거는 지원하지 않아요' }

  it('고친 칸의 메모만 지운다', () => {
    expect(dropEditedNotes(notes, before, { ...before, where: '교토' })).toEqual({
      modes: '자전거는 지원하지 않아요',
    })
    expect(dropEditedNotes(notes, before, { ...before, modes: ['walk'] })).toEqual({
      area: '준비 중',
    })
  })

  it('하고 싶은 것을 고쳐도 다른 칸의 메모는 그대로', () => {
    expect(dropEditedNotes(notes, before, { ...before, wish: '말차' })).toEqual(notes)
  })
})

describe('착지 지역', () => {
  it('목록에 있는 지역은 그대로, 없으면 교토', () => {
    expect(landingArea(' 오사카 ')).toBe('오사카')
    expect(landingArea('도쿄')).toBe('교토')
    expect(landingArea('')).toBe('교토')
  })

  it('지역마다 카메라가 다르다', () => {
    expect(landingCamera('오사카').low.lat).not.toBe(landingCamera('교토').low.lat)
  })
})
