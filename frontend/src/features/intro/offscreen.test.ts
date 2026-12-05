import { describe, expect, it } from 'vitest'
import { dirOf, edgeTags } from './offscreen'

// 보이는 지도: 가로 0~1000, 세로 100~700. 가운데 (500, 400)
const BOX = { left: 0, top: 100, right: 1000, bottom: 700 }

describe('화면 밖 스팟 꼬리표', () => {
  it('보이는 곳 안의 스팟은 꼬리표가 없다', () => {
    expect(edgeTags([{ id: 'a', name: '난젠지', x: 500, y: 400 }], BOX)).toEqual([])
  })

  it('오른쪽으로 나가면 오른쪽 가장자리, 가운데 높이에 붙는다', () => {
    const [t] = edgeTags([{ id: 'a', name: '난젠지', x: 1400, y: 400 }], BOX)
    expect(t).toMatchObject({ edge: 'right', x: 990, y: 400, dir: '오른쪽', ids: ['a'] })
  })

  it('위로 나가면 위 가장자리 — 조건 칩 아래(top) 기준', () => {
    const [t] = edgeTags([{ id: 'a', name: '난젠지', x: 500, y: -300 }], BOX)
    expect(t).toMatchObject({ edge: 'top', x: 500, y: 110, dir: '위' })
  })

  it('모서리 쪽은 꼬리표가 잘리지 않게 안쪽으로 당긴다', () => {
    const [t] = edgeTags([{ id: 'a', name: '난젠지', x: 2100, y: -600 }], BOX)
    expect(t!.edge).toBe('top')
    expect(t!.x).toBe(1000 - 10 - 72)
    expect(t!.dir).toBe('오른쪽 위')
  })

  it('같은 쪽에 몰린 스팟은 앞에 온 것을 대표로 묶는다', () => {
    const tags = edgeTags(
      [
        { id: 'a', name: '난젠지', x: 1400, y: 400 },
        { id: 'b', name: '에이칸도', x: 1500, y: 420 },
        { id: 'c', name: '도후쿠지', x: -400, y: 400 },
      ],
      BOX,
    )
    expect(tags.map((t) => [t.name, t.more, t.ids])).toEqual([
      ['난젠지', 1, ['a', 'b']],
      ['도후쿠지', 0, ['c']],
    ])
  })

  it('여덟 방향으로 읽는다 — 화면 좌표라 아래가 +90도', () => {
    expect([0, 45, 90, 135, 180, -135, -90, -45].map(dirOf)).toEqual([
      '오른쪽',
      '오른쪽 아래',
      '아래',
      '왼쪽 아래',
      '왼쪽',
      '왼쪽 위',
      '위',
      '오른쪽 위',
    ])
  })
})
