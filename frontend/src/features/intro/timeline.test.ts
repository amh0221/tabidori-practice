import { describe, expect, it } from 'vitest'
import { fillFromExample, formatKoreanDate, nextSunday } from './oneLine'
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

describe('한 줄 → 칸 채우기 (예시 값)', () => {
  it('돌아오는 일요일: 오늘이 일요일이면 7일 뒤', () => {
    expect(formatKoreanDate(nextSunday(new Date(2026, 10, 22)))).toBe('11월 29일 일요일') // 일
    expect(formatKoreanDate(nextSunday(new Date(2026, 10, 24)))).toBe('11월 29일 일요일') // 화
    expect(formatKoreanDate(nextSunday(new Date(2026, 11, 28)))).toBe('1월 3일 일요일') // 월, 해 넘김
  })

  it('이동수단은 도보·전철', () => {
    expect(fillFromExample(new Date(2026, 10, 22)).modes).toEqual(['walk', 'transit'])
  })
})
