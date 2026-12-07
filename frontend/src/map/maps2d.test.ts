import { describe, expect, it } from 'vitest'
import { project, rangeToZoom } from './maps2d'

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

describe('점 → 화면 위치(가운데에서 px)', () => {
  const kyoto = { lat: 35.0, lng: 135.77 }
  it('가운데는 0, 동쪽은 오른쪽(+x), 북쪽은 위(-y)', () => {
    expect(project(kyoto, kyoto, 15)).toEqual({ dx: 0, dy: 0 })
    const east = project({ lat: 35.0, lng: 135.78 }, kyoto, 15)
    const north = project({ lat: 35.01, lng: 135.77 }, kyoto, 15)
    expect(east.dx).toBeGreaterThan(0)
    expect(Math.abs(east.dy)).toBeLessThan(1e-6)
    expect(north.dy).toBeLessThan(0)
  })

  it('경도 0.01도는 줌 15 에서 약 233px, 줌이 1 오르면 두 배', () => {
    // 256 · 2^15 · 0.01/360 ≈ 233
    expect(project({ lat: 35, lng: 135.78 }, kyoto, 15).dx).toBeCloseTo(233.0, 0)
    expect(project({ lat: 35, lng: 135.78 }, kyoto, 16).dx).toBeCloseTo(466.0, 0)
  })
})
