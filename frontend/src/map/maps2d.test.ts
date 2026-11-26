import { describe, expect, it } from 'vitest'
import { rangeToZoom } from './maps2d'

// 3D 카메라 거리 → 2D 줌. 화면 높이 900px 기준
describe('3D 거리 → 2D 줌', () => {
  it('일본 전체(2,400km)는 줌 5~7, 교토 착지(1.5km)는 줌 16~17', () => {
    expect(rangeToZoom(2_400_000, 36.2, 900)).toBeGreaterThan(5)
    expect(rangeToZoom(2_400_000, 36.2, 900)).toBeLessThan(7)
    expect(rangeToZoom(1500, 35.0, 900)).toBeGreaterThan(16)
    expect(rangeToZoom(1500, 35.0, 900)).toBeLessThan(17)
  })

  it('두 배 멀어지면 줌이 정확히 1 줄어든다', () => {
    expect(rangeToZoom(3000, 35, 900)).toBeCloseTo(rangeToZoom(1500, 35, 900) - 1, 6)
  })

  it('줌은 0~22 안으로 자른다', () => {
    expect(rangeToZoom(1, 35, 900)).toBe(22)
    expect(rangeToZoom(1e12, 35, 900)).toBe(0)
  })
})
