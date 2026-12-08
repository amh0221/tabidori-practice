import { describe, expect, it } from 'vitest'
import { answerText, hasAsk } from './answer'

const ev = (context: Record<string, unknown>, name = 'pick') => ({
  name,
  context,
  sourceComponentId: 'ask',
})

describe('answerText', () => {
  it('칩은 고른 글 그대로, 날짜는 한국어 날짜로 — 이벤트 이름과 상관없이', () => {
    expect(answerText(ev({ value: '전망 · 사진' }, 'choose_day'))).toBe('전망 · 사진')
    expect(answerText(ev({ date: '2026-12-20' }, 'pick_date'))).toMatch(/12월 20일 일요일$/)
  })

  it('실린 값이 없는 동작(담기 등)은 답장으로 보내지 않는다', () => {
    expect(answerText(ev({ spotId: 'nanzenji' }, 'add_spot'))).toBeNull()
    expect(answerText(ev({ value: '  ' }))).toBeNull()
    expect(answerText(ev({ date: '다음 주' }))).toBeNull()
  })
})

describe('hasAsk', () => {
  it('칩 · 날짜 고르기가 있는 화면만 — 처음 만들 때든 나중에 붙을 때든', () => {
    const made = { createSurface: { components: [{ component: 'ChoiceChips' }] } }
    const later = { updateComponents: { components: [{ component: 'DateAsk' }] } }
    const cards = { updateComponents: { components: [{ component: 'SpotCard' }] } }
    expect(hasAsk([made])).toBe(true)
    expect(hasAsk([cards, later])).toBe(true)
    expect(hasAsk([cards, { updateDataModel: {} }])).toBe(false)
  })
})
