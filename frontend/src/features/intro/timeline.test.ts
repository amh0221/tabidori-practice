import { describe, expect, it } from 'vitest'
import { LAUNCH_TIMELINE, LAUNCH_TOTAL_MS, PHASES, reached, reachedClasses } from './timeline'

describe('시작 연출 타임라인', () => {
  it('[접어서 날리기]부터 끝까지 4초 이내', () => {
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
      'at-stamp',
      'at-fold',
      'at-plane',
    ])
  })
})
