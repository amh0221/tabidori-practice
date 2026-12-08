import { describe, expect, it } from 'vitest'
import { landing, landingFor } from './areas'
import { dropEditedNotes, EMPTY_ITINERARY, fromReading, hasAnyField, planSeed } from './oneLine'

const AREAS = [
  { area_id: 1, name: '오사카', lat: 34.6873, lng: 135.5259 },
  { area_id: 2, name: '교토', lat: 35.0035, lng: 135.768 },
]

describe('서버 응답 → 칸', () => {
  it('비운 칸은 null, 이유는 칸별로 하나', () => {
    const { trip, notes } = fromReading({
      area: null,
      date: '2026-11-29',
      modes: ['walk'],
      wish: null,
      notes: [
        { field: 'area', message: '삿포로는 준비 중' },
        { field: 'area', message: '두 번째는 무시' },
      ],
    })
    expect(trip).toEqual({ area: null, date: '2026-11-29', modes: ['walk'], wish: '' })
    expect(notes).toEqual({ area: '삿포로는 준비 중' })
  })

  it('칸에 하나라도 있으면 받아 적기를 건너뛴다', () => {
    expect(hasAnyField(EMPTY_ITINERARY)).toBe(false)
    expect(hasAnyField({ ...EMPTY_ITINERARY, modes: ['car'] })).toBe(true)
    expect(hasAnyField({ ...EMPTY_ITINERARY, date: '2026-11-29' })).toBe(true)
  })
})

describe('고친 칸의 메모 지우기', () => {
  const before = { ...EMPTY_ITINERARY, date: '2026-11-29' }
  const notes = { area: '준비 중', modes: '자전거는 지원하지 않아요' }

  it('고친 칸의 메모만 지운다', () => {
    expect(dropEditedNotes(notes, before, { ...before, area: '교토' })).toEqual({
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

describe('착지 카메라', () => {
  it('서버가 준 좌표로 만든다', () => {
    expect(landingFor(AREAS, '오사카')).toEqual(landing(AREAS[0]!))
    expect(landingFor(AREAS, '오사카')?.low.lat).toBe(34.6873)
  })

  it('목록에 없으면 null — 카메라를 움직이지 않는다', () => {
    expect(landingFor(AREAS, '도쿄')).toBeNull()
    expect(landingFor(AREAS, null)).toBeNull()
  })
})

describe('일정 만들기 요청', () => {
  it('지역 이름을 번호로 바꾸고 날짜 · 이동수단을 싣는다', () => {
    const trip = { ...EMPTY_ITINERARY, area: '교토', date: '2026-12-20', modes: ['car' as const] }
    expect(planSeed(trip, AREAS)).toEqual({
      area_id: 2,
      date: '2026-12-20',
      allowed_modes: ['car'],
    })
  })

  it('이동수단을 안 골랐으면 보내지 않는다(서버가 도보 · 전철로 채운다)', () => {
    expect(planSeed({ ...EMPTY_ITINERARY, area: '오사카' }, AREAS)).toEqual({
      area_id: 1,
      date: null,
    })
  })

  it('목록에 없는 지역(목록을 못 불러옴)이면 만들지 않는다', () => {
    expect(planSeed({ ...EMPTY_ITINERARY, area: '교토' }, [])).toBeNull()
    expect(planSeed(EMPTY_ITINERARY, AREAS)).toBeNull()
  })
})
