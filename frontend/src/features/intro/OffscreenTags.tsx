// 화면 밖으로 나간 스팟 — 보이는 지도 가장자리에 방향 꼬리표. 누르면 그 스팟으로 간다
// 설계: notes/generative-ui.md
import { useEffect, useState } from 'react'
import type { LatLng, MapPin, MapView } from '../../map/loader'
import { type EdgeTag, edgeTags } from './offscreen'
import type { Box } from './pinLayout'
import { viewBox } from './usePinLayout'

type Spot = LatLng & { id: string; name: string }

const sameTags = (a: EdgeTag[], b: EdgeTag[]) => JSON.stringify(a) === JSON.stringify(b)

/**
 * 점은 화면 밖이어도 펼친 카드가 보이는 곳에 걸쳐 있으면 잃어버린 게 아니다 — 꼬리표가 카드 위에 겹쳐 글을 가린다(12/05 실측)
 */
function cardInView(pin: MapPin | null | undefined, box: Box): boolean {
  const card = pin?.el.querySelector('.spot-pin-card')
  const r = card?.getBoundingClientRect()
  if (!card || !r?.width || getComputedStyle(card).visibility === 'hidden') return false
  return r.right > box.left && r.left < box.right && r.bottom > box.top && r.top < box.bottom
}

export default function OffscreenTags(p: {
  map: MapView | null
  /** 지금 화면의 핀(꽂힌 순서) */
  spots: Spot[]
  /** 핀 자리 — 펼친 카드가 아직 보이는지 본다 */
  pins: Record<string, MapPin | null>
  /** 펼친 카드. 지도가 안 움직여도 카드를 접거나 펴면 다시 잰다(접으면 가려졌던 꼬리표가 나와야 한다) */
  open: string | null
  /** 붙여도 되나 — 패널이 열리고 종이새가 첫 카드를 놓은 뒤. 그 전에는 카메라가 맞춰지는 중이라 꼬리표가 튄다 */
  active: boolean
  onGo: (ids: string[]) => void
}) {
  const { map, spots, pins, open, active } = p
  const [tags, setTags] = useState<EdgeTag[]>([])

  // 지도가 움직이는 동안(끌기 · 확대 · 맞추기) 다시 잰다. 한 프레임에 한 번만
  useEffect(() => {
    if (!map || !active) return
    let raf = 0
    const measure = () => {
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        const box = viewBox()
        const fars = spots.flatMap((s) => {
          const at = map.toScreen(s)
          return at && !cardInView(pins[s.id], box) ? [{ id: s.id, name: s.name, ...at }] : []
        })
        const next = edgeTags(fars, box)
        setTags((prev) => (sameTags(prev, next) ? prev : next))
      })
    }
    measure()
    const offMove = map.onMove(measure)
    const offIdle = map.onIdle(measure)
    window.addEventListener('resize', measure)
    return () => {
      cancelAnimationFrame(raf)
      offMove()
      offIdle()
      window.removeEventListener('resize', measure)
    }
    // open 은 계산에 쓰지 않지만 카드가 접히고 펴질 때 다시 재려고 둔다
  }, [map, spots, pins, open, active])

  if (!map || !active || tags.length === 0) return null
  return (
    <div className="edge-tags">
      {tags.map((t) => {
        const name = t.more ? `${t.name} 외 ${t.more}곳` : t.name
        return (
          <button
            key={t.ids.join(',')}
            type="button"
            className={`edge-tag is-${t.edge}`}
            style={{ left: t.x, top: t.y }}
            // 화면 읽기는 화살표를 못 보므로 방향을 말로 — "난젠지, 오른쪽 위"
            aria-label={`${name}, ${t.dir}`}
            onClick={() => p.onGo(t.ids)}
          >
            <svg
              className="edge-tag-arrow"
              viewBox="0 0 12 12"
              aria-hidden="true"
              style={{ rotate: `${t.angle}deg` }}
            >
              <path d="M2 6h8M6.5 2.5 10 6 6.5 9.5" />
            </svg>
            <span>{name}</span>
          </button>
        )
      })}
    </div>
  )
}
