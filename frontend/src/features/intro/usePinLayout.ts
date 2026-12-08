// 지도 위 핀이 겹치지 않게: 가까운 핀은 묶고(대표 꼬리표 "이름 외 n곳"), 펼친 카드는 다른 핀을 덜 가리는 쪽으로 편다.
// 카메라가 멈출 때마다 화면 위치를 다시 재서 정한다. 계산 자체는 pinLayout.ts(순수 함수)
import { useCallback, useEffect, useMemo, useState } from 'react'
import type { MapPin, MapView } from '../../map/loader'
import { panelRect, TRAY_GAP, TRAY_H } from './panel'
import { type Box, group, pickSide, type Side } from './pinLayout'

const SIDE_CLASS: Record<Side, string> = {
  up: 'is-side-up',
  right: 'is-side-right',
  left: 'is-side-left',
  down: 'is-side-down',
}
const boxOf = (el: Element | null | undefined): Box | null => {
  const r = el?.getBoundingClientRect()
  return r && r.width ? { left: r.left, top: r.top, right: r.right, bottom: r.bottom } : null
}
const sameGroups = (a: string[][], b: string[][]) => JSON.stringify(a) === JSON.stringify(b)

/** 카드가 들어가도 되는 곳 — 대화 패널 · 위쪽 조건 칩을 뺀 지도. 화면 밖 꼬리표도 이 테두리에 붙는다 */
export function viewBox(): Box {
  const panel = panelRect()
  const w = window.innerWidth
  const h = window.innerHeight
  const tags = document.querySelector('.trip-tags')?.getBoundingClientRect().bottom ?? 0
  if (w <= 600) return { left: 0, top: tags, right: w, bottom: panel.top - 8 }
  // 아래는 트레이(종이 벽) 위까지 — 꼬리표 · 카드가 트레이 위에 얹히지 않게. 접혀 있으면 접힌 띠 위까지
  const tray = document.querySelector('.tray')?.getBoundingClientRect()
  // 아직 그려지지 않았으면(높이 0) 펼친 트레이 높이로 어림한다
  const bottom = (tray && tray.height > 0 ? tray.top : h - TRAY_GAP - TRAY_H) - 8
  // 패널은 트레이 위에서 끝나 그 아래(트레이 옆)는 비지만, 거기엔 트레이가 있으니 패널 왼쪽까지로 둔다
  return { left: 0, top: tags, right: panel.left - 8, bottom }
}

export function usePinLayout(
  map: MapView | null,
  pins: Record<string, MapPin | null>,
  /** 펼치려는 카드. 묶음에 들어가 있으면 접힌다(축소해서 전체를 보는 중이므로) */
  openId: string | null,
  /** 그 핀들이 보이게 확대한다 — 묶음을 누를 때 */
  focus: (ids: string[]) => void,
) {
  const [groups, setGroups] = useState<string[][]>([])
  // 묶인 핀 → 그 묶음(둘 이상일 때만)
  const grouped = useMemo(
    () =>
      new Map(groups.filter((g) => g.length > 1).flatMap((g) => g.map((id) => [id, g] as const))),
    [groups],
  )
  const shown = openId && !grouped.has(openId) ? openId : null

  const measure = useCallback(() => {
    const live = Object.entries(pins).flatMap(([id, pin]) => (pin ? [{ id, el: pin.el }] : []))
    const dots = live.flatMap(({ id, el }) => {
      const b = boxOf(el.querySelector('.spot-pin-dot'))
      return b ? [{ id, box: b, x: (b.left + b.right) / 2, y: (b.top + b.bottom) / 2 }] : []
    })
    // 아직 그려지지 않은 핀이 있으면(첫 프레임 · 시험 환경) 다음에 잰다
    if (dots.length < live.length || dots.length === 0) return
    const next = group(dots)
    const merged = new Set(next.flatMap((g) => g.slice(1)))
    for (const { id, el } of live) el.classList.toggle('is-merged', merged.has(id))
    setGroups((prev) => (sameGroups(prev, next) ? prev : next))

    // 펼친 카드의 쪽. 묶여서 접히면 정할 것이 없다
    const lone = openId && !next.some((g) => g.length > 1 && g.includes(openId)) ? openId : null
    const pin = lone ? live.find((l) => l.id === lone) : undefined
    const card = pin?.el.querySelector<HTMLElement>('.spot-pin-card')
    const me = dots.find((d) => d.id === lone)
    if (!pin || !card || !me) return
    const others = live
      .filter((l) => l.id !== lone && !merged.has(l.id))
      .flatMap((l) => [
        boxOf(l.el.querySelector('.spot-pin-dot')),
        boxOf(l.el.querySelector('.spot-pin-label')),
      ])
      .filter((b): b is Box => b !== null)
    const side = pickSide(me.box, { w: card.offsetWidth, h: card.offsetHeight }, others, viewBox())
    for (const { el } of live) el.classList.remove(...Object.values(SIDE_CLASS))
    pin.el.classList.add(SIDE_CLASS[side])
  }, [pins, openId])

  // 카메라가 멈출 때 · 핀이나 펼친 카드가 바뀐 뒤(그려진 다음 프레임에) 다시 잰다
  useEffect(() => map?.onIdle(measure), [map, measure])
  useEffect(() => {
    const raf = requestAnimationFrame(measure)
    return () => cancelAnimationFrame(raf)
  }, [measure, shown])

  // 펼친 카드는 다른 핀(점 · 이름표) 위에 — 옆 핀의 꼬리표가 카드를 뚫고 나오지 않게(12/08 QA)
  useEffect(() => {
    for (const [id, pin] of Object.entries(pins)) pin?.front?.(id === shown)
  }, [pins, shown])

  const isOpen = useCallback((id: string) => id === shown, [shown])
  const tag = useCallback(
    (id: string) => {
      const g = grouped.get(id)
      return g && g[0] === id ? { more: g.length - 1, onPress: () => focus(g) } : null
    },
    [grouped, focus],
  )
  return { isOpen, tag }
}
