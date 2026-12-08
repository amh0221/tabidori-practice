// 착지 화면의 스팟 핀. 카드(생성형 UI 부품)가 자리를 달라고 하면 지도에 핀을 꽂고 그 DOM 자리를 돌려준다
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { Placement } from '../../catalog/placement'
import type { SpotView } from '../../catalog/types'
import type { Inset, LatLng, MapPin, MapView } from '../../map/loader'

/**
 * 핀 자리 안의 점. 카드는 그 위에 얹힌다(landing.css .spot-pin).
 * 눌러도 그 카드가 펼쳐진다 — 키보드 · 화면 읽기는 이름 꼬리표(버튼)가 맡아서 점은 숨겨 둔다
 */
function dot(onPick: () => void): HTMLElement {
  const d = document.createElement('span')
  d.className = 'spot-pin-dot'
  d.setAttribute('aria-hidden', 'true')
  d.addEventListener('click', onPick)
  return d
}

const FOCUS_MAX_ZOOM = 16

const hasPoint = (s: SpotView | undefined): s is SpotView & LatLng =>
  typeof s?.lat === 'number' && typeof s?.lng === 'number'

/** fitNow: 카메라를 맞춰도 되나 — 종이새가 나는 동안 지도가 움직이면 타일이 비어 보인다(12/02 실측) */
export function useSpotPins(
  map: MapView | null,
  inset: Inset,
  fitNow: boolean,
  /** 점을 눌렀을 때 — 그 카드를 펼친다 */
  onPick: (id: string) => void,
  /** 화면 번호. 답장이 화면을 다시 짜면 바뀐다 — 이전 화면의 핀을 모두 뗀다 */
  screen = 0,
) {
  const pick = useRef(onPick)
  useEffect(() => {
    pick.current = onPick
  }, [onPick])
  // 스팟 id → 자리. null 은 지도가 자리를 못 붙인 경우(카드는 패널에 남는다)
  const [pins, setPins] = useState<Record<string, MapPin | null>>({})
  // 핀의 자리와 이름 — 화면 밖 꼬리표가 쓴다. 그리기 중에 ref 를 읽지 않으려고 상태로 둔다(같은 id 는 같은 스팟이라 지우지 않는다)
  const [where, setWhere] = useState<Record<string, LatLng & { name: string }>>({})
  const asked = useRef(new Map<string, LatLng>())
  const live = useRef<Record<string, MapPin | null>>({})
  // 지금 핀들이 속한 화면. 새 화면의 카드는 그리는 차례상 부모의 효과보다 먼저 자리를 달라고 하므로,
  // 떼기는 그 첫 요청에서 한다(효과에서 떼면 방금 꽂은 새 핀까지 지운다)
  const shownFor = useRef(screen)
  const drop = () => {
    Object.values(live.current).forEach((p) => p?.remove())
    live.current = {}
    asked.current.clear()
  }

  const request = useCallback(
    (id: string, spot: SpotView | undefined) => {
      if (shownFor.current !== screen) {
        drop()
        shownFor.current = screen
        setPins({})
      }
      if (!map || !id || !hasPoint(spot) || asked.current.has(id)) return
      asked.current.set(id, { lat: spot.lat, lng: spot.lng })
      map
        .pin({ lat: spot.lat, lng: spot.lng })
        .catch(() => null)
        .then((pin) => {
          // 꽂히는 사이 화면이 바뀌었으면 버린다
          if (shownFor.current !== screen) return pin?.remove()
          if (pin) {
            pin.el.className = 'spot-pin'
            pin.el.prepend(dot(() => pick.current(id)))
          }
          live.current[id] = pin
          setPins((p) => ({ ...p, [id]: pin }))
          setWhere((w) => ({ ...w, [id]: { lat: spot.lat, lng: spot.lng, name: spot.name } }))
        })
    },
    [map, screen],
  )

  const slot = useCallback(
    (id: string, spot: SpotView | undefined) => {
      if (!map || !hasPoint(spot)) return null
      if (!(id in pins)) return undefined
      return pins[id]?.el ?? null
    },
    [map, pins],
  )

  // 핀이 늘 때마다 모두 보이게 카메라를 맞춘다(패널 · 칩 몫은 비켜서)
  const placed = Object.keys(pins).filter((id) => pins[id])
  const key = placed.join(',')
  const { top, right, bottom, left } = inset
  useEffect(() => {
    if (!map || !key || !fitNow) return
    map.fit(
      key.split(',').map((id) => asked.current.get(id)!),
      { top, right, bottom, left },
    )
  }, [map, key, fitNow, top, right, bottom, left])

  /** 핀을 모두 뗀다 — 처음부터 다시 할 때 · 화면을 떠날 때 */
  const clear = useCallback(() => {
    drop()
    setPins({})
  }, [])
  useEffect(() => clear, [clear])
  // 새 화면에 카드가 하나도 없으면 자리 요청이 오지 않는다 — 그래도 이전 핀은 뗀다
  useEffect(() => {
    if (shownFor.current === screen) return
    shownFor.current = screen
    clear()
  }, [screen, clear])

  /**
   * 그 핀들이 모두 보이게 맞춘다 — 묶음을 누를 때. 핀이 풀릴 만큼 확대된다.
   * 16 이면 화면 1px 이 약 2m 라 80m 떨어진 두 곳도 꼬리표가 갈라진다. 그 이상은 거리 한 블록이 화면을 채운다
   */
  const focus = useCallback(
    (ids: string[]) => {
      const points = ids.flatMap((id) => asked.current.get(id) ?? [])
      if (map && points.length) map.fit(points, { top, right, bottom, left }, FOCUS_MAX_ZOOM)
    },
    [map, top, right, bottom, left],
  )

  /** 꽂힌 핀의 자리와 이름 — 화면 밖으로 나간 스팟의 꼬리표(OffscreenTags)가 쓴다. 꽂힌 순서대로 */
  const spots = useMemo(
    () => (key ? key.split(',').flatMap((id) => (where[id] ? [{ id, ...where[id] }] : [])) : []),
    [key, where],
  )

  // 펼침(isOpen · open)은 화면이 정한다 — Landing.tsx
  const placement: Pick<Placement, 'request' | 'slot'> = useMemo(
    () => ({ request, slot }),
    [request, slot],
  )
  return { placement, pins, spots, clear, focus }
}
