import { describe, expect, it } from 'vitest'
import { type Box, cardBox, group, pickSide } from './pinLayout'

const dotAt = (x: number, y: number): Box => ({
  left: x - 9,
  right: x + 9,
  top: y - 9,
  bottom: y + 9,
})
const VIEW: Box = { left: 0, top: 0, right: 1200, bottom: 800 }
const CARD = { w: 200, h: 230 }

describe('가까운 핀 묶기', () => {
  it('꼬리표가 겹칠 만큼 가까운 점은 하나로 묶고, 먼저 꽂힌 점이 대표', () => {
    expect(
      group([
        { id: 'nanzenji', x: 500, y: 400 },
        { id: 'eikando', x: 505, y: 370 },
        { id: 'ippodo', x: 100, y: 300 },
      ]),
    ).toEqual([['nanzenji', 'eikando'], ['ippodo']])
  })

  it('대표에서 먼 점은 사슬처럼 이어 붙이지 않는다', () => {
    expect(
      group([
        { id: 'a', x: 0, y: 0 },
        { id: 'b', x: 80, y: 0 },
        { id: 'c', x: 160, y: 0 },
      ]),
    ).toEqual([['a', 'b'], ['c']])
  })
})

describe('카드를 펼칠 쪽', () => {
  it('막는 것이 없으면 위(기본)', () => {
    expect(pickSide(dotAt(600, 500), CARD, [], VIEW)).toBe('up')
  })

  it('위에 다른 핀의 꼬리표가 있으면 비켜 펼친다', () => {
    const tag: Box = { left: 560, right: 640, top: 380, bottom: 410 }
    const side = pickSide(dotAt(600, 500), CARD, [tag], VIEW)
    expect(side).not.toBe('up')
    const b = cardBox(dotAt(600, 500), CARD, side)
    expect(
      b.right <= tag.left || b.left >= tag.right || b.bottom <= tag.top || b.top >= tag.bottom,
    ).toBe(true)
  })

  it('화면 위쪽 가장자리의 점은 카드가 잘리지 않게 아래로', () => {
    expect(pickSide(dotAt(600, 60), CARD, [], VIEW)).toBe('down')
  })

  it('잘리는 것이 핀을 조금 가리는 것보다 나쁘다', () => {
    const small: Box = { left: 600, right: 620, top: 90, bottom: 110 }
    expect(pickSide(dotAt(600, 60), CARD, [small], VIEW)).toBe('down')
  })
})
