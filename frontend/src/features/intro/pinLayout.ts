// 지도 위 핀끼리 겹치지 않게 놓는 계산. 화면 px 만 다룬다 — 지도 · DOM 을 모르는 순수 함수라 따로 시험한다

export interface Box {
  left: number
  top: number
  right: number
  bottom: number
}
export interface Dot {
  id: string
  x: number
  y: number
}
/** 카드가 점의 어느 쪽에 펼쳐지나 */
export type Side = 'up' | 'right' | 'left' | 'down'

/** 이름 꼬리표 하나가 차지하는 몫(px). 이보다 가까운 점끼리는 꼬리표가 겹쳐 하나로 묶는다 */
export const NEAR = { x: 96, y: 40 }
/** 점과 카드 사이 간격(px) — landing.css 의 .spot-pin 카드 자리와 맞춘다 */
export const GAP = 8

/**
 * 가까운 점끼리 묶는다. 앞에 온 점이 묶음의 대표 — 순서는 핀이 꽂힌 순서.
 * 대표에 가까운 점만 들어간다(사슬처럼 길게 이어 붙이지 않는다 — 묶음이 화면을 가로지르지 않게)
 */
export function group(dots: Dot[]): string[][] {
  const out: { lead: Dot; ids: string[] }[] = []
  for (const d of dots) {
    const near = out.find(
      (g) => Math.abs(g.lead.x - d.x) < NEAR.x && Math.abs(g.lead.y - d.y) < NEAR.y,
    )
    if (near) near.ids.push(d.id)
    else out.push({ lead: d, ids: [d.id] })
  }
  return out.map((g) => g.ids)
}

const area = (b: Box) => Math.max(0, b.right - b.left) * Math.max(0, b.bottom - b.top)
const overlap = (a: Box, b: Box) =>
  area({
    left: Math.max(a.left, b.left),
    top: Math.max(a.top, b.top),
    right: Math.min(a.right, b.right),
    bottom: Math.min(a.bottom, b.bottom),
  })

/** 점(dot 의 상자) 옆 그 쪽에 펼친 카드가 차지할 자리 */
export function cardBox(dot: Box, size: { w: number; h: number }, side: Side): Box {
  const cx = (dot.left + dot.right) / 2
  const cy = (dot.top + dot.bottom) / 2
  if (side === 'up')
    return {
      left: cx - size.w / 2,
      right: cx + size.w / 2,
      bottom: dot.top - GAP,
      top: dot.top - GAP - size.h,
    }
  if (side === 'down')
    return {
      left: cx - size.w / 2,
      right: cx + size.w / 2,
      top: dot.bottom + GAP,
      bottom: dot.bottom + GAP + size.h,
    }
  if (side === 'left')
    return {
      right: dot.left - GAP,
      left: dot.left - GAP - size.w,
      top: cy - size.h / 2,
      bottom: cy + size.h / 2,
    }
  return {
    left: dot.right + GAP,
    right: dot.right + GAP + size.w,
    top: cy - size.h / 2,
    bottom: cy + size.h / 2,
  }
}

// 같은 점수면 이 순서 — 위가 기본(메모를 핀 위에 붙인 모양)
const SIDES: Side[] = ['up', 'right', 'left', 'down']

/**
 * 카드를 펼칠 쪽을 고른다: 다른 핀 · 꼬리표를 가장 덜 가리고, 볼 수 있는 곳(view — 패널 · 조건 칩을 뺀 지도)
 * 밖으로 덜 나가는 쪽. 화면 밖으로 잘리는 것이 핀을 조금 가리는 것보다 나쁘다
 */
export function pickSide(dot: Box, size: { w: number; h: number }, others: Box[], view: Box): Side {
  let best: Side = 'up'
  let bestScore = Infinity
  for (const side of SIDES) {
    const b = cardBox(dot, size, side)
    const hidden = others.reduce((s, o) => s + overlap(b, o), 0)
    const outside = area(b) - overlap(b, view)
    const score = hidden + outside * 3
    if (score < bestScore - 0.5) {
      best = side
      bestScore = score
    }
  }
  return best
}
