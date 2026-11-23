import { describe, expect, it } from 'vitest'
import { countLoad, DAILY_LIMIT } from './maps3d'

function memory() {
  const m = new Map<string, string>()
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
  }
}

describe('3D 지도 하루 로드 한도 (이 브라우저)', () => {
  it('한도까지는 허용하고, 넘으면 막는다', () => {
    const s = memory()
    for (let i = 0; i < DAILY_LIMIT; i++) expect(countLoad(s, '2026-11-22')).toBe(true)
    expect(countLoad(s, '2026-11-22')).toBe(false)
  })

  it('날짜가 바뀌면 다시 센다', () => {
    const s = memory()
    for (let i = 0; i < DAILY_LIMIT; i++) countLoad(s, '2026-11-22')
    expect(countLoad(s, '2026-11-23')).toBe(true)
  })

  it('저장소가 깨져 있어도 지도는 띄운다', () => {
    const s = { getItem: () => '{깨진 값', setItem: () => {} }
    expect(countLoad(s, '2026-11-22')).toBe(true)
  })
})
