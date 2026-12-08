// 화면 밖으로 나간 스팟을 보이는 지도 가장자리에 붙이는 계산. 화면 px 만 다룬다 — 지도 · DOM 을 모르는 순수 함수라 따로 시험한다
import type { Box } from './pinLayout'

export interface Far {
  id: string
  name: string
  /** 브라우저 창 px. 보이는 영역 밖일 수 있다 */
  x: number
  y: number
}

/** 꼬리표가 붙는 가장자리 — 꼬리표를 어느 쪽으로 붙일지(landing.css .edge-tag.is-…) 정한다 */
export type Edge = 'top' | 'right' | 'bottom' | 'left'

export interface EdgeTag {
  /** 묶인 스팟들. 맨 앞이 대표(이름이 보이는 것) */
  ids: string[]
  name: string
  /** 묶음이면 나머지 개수 — "난젠지 외 1곳" */
  more: number
  x: number
  y: number
  edge: Edge
  /** 화살표가 가리키는 각도(도). 0 = 오른쪽, 90 = 아래 */
  angle: number
  /** 화면 읽기용 방향 — "오른쪽 위" */
  dir: string
}

/** 가장자리에서 띄우는 간격(px) */
const PAD = 10
/** 위 · 아래 가장자리의 꼬리표는 이름이 길어 모서리에서 이만큼 안쪽까지만(꼬리표 반 폭 정도) */
const CORNER_X = 72
/** 왼쪽 · 오른쪽 가장자리의 꼬리표 반 높이 */
const CORNER_Y = 18
/** 같은 가장자리에서 이보다 가까운 꼬리표는 겹치므로 하나로 묶는다. 위 · 아래는 꼬리표가 옆으로 길어 x 를 넓게 */
const NEAR = { across: 132, along: 44 }

const DIRS = ['오른쪽', '오른쪽 아래', '아래', '왼쪽 아래', '왼쪽', '왼쪽 위', '위', '오른쪽 위']

/** 각도 → 여덟 방향. 화면 좌표라 아래가 +90 */
export function dirOf(angle: number): string {
  const i = Math.round((((angle % 360) + 360) % 360) / 45) % 8
  return DIRS[i]!
}

const inside = (p: { x: number; y: number }, b: Box) =>
  p.x >= b.left && p.x <= b.right && p.y >= b.top && p.y <= b.bottom

/**
 * 보이는 영역(box) 밖에 있는 스팟마다, 가운데에서 그 스팟을 향한 선이 가장자리와 만나는 곳에 꼬리표를 놓는다.
 * 같은 가장자리에서 가까운 것끼리 묶는다(대표는 앞에 온 것 — 핀이 꽂힌 순서).
 */
export function edgeTags(fars: Far[], box: Box): EdgeTag[] {
  const cx = (box.left + box.right) / 2
  const cy = (box.top + box.bottom) / 2
  const halfW = (box.right - box.left) / 2 - PAD
  const halfH = (box.bottom - box.top) / 2 - PAD
  if (halfW <= 0 || halfH <= 0) return []

  const placed: EdgeTag[] = []
  for (const f of fars) {
    if (inside(f, box)) continue
    const dx = f.x - cx
    const dy = f.y - cy
    const angle = (Math.atan2(dy, dx) * 180) / Math.PI
    // 가운데에서 선을 그어 먼저 닿는 가장자리
    const tx = dx === 0 ? Infinity : halfW / Math.abs(dx)
    const ty = dy === 0 ? Infinity : halfH / Math.abs(dy)
    const t = Math.min(tx, ty)
    let edge: Edge
    let x = cx + dx * t
    let y = cy + dy * t
    if (tx <= ty) {
      edge = dx > 0 ? 'right' : 'left'
      y = Math.min(Math.max(y, box.top + PAD + CORNER_Y), box.bottom - PAD - CORNER_Y)
    } else {
      edge = dy > 0 ? 'bottom' : 'top'
      x = Math.min(Math.max(x, box.left + PAD + CORNER_X), box.right - PAD - CORNER_X)
    }
    const wide = edge === 'top' || edge === 'bottom'
    const near = placed.find(
      (g) =>
        g.edge === edge &&
        Math.abs(g.x - x) < (wide ? NEAR.across : NEAR.along) &&
        Math.abs(g.y - y) < NEAR.along,
    )
    if (near) {
      near.ids.push(f.id)
      near.more += 1
      continue
    }
    placed.push({ ids: [f.id], name: f.name, more: 0, x, y, edge, angle, dir: dirOf(angle) })
  }
  return placed
}
