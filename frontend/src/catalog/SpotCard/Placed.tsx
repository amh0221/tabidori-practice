import { type ReactNode, useContext, useEffect } from 'react'
import { createPortal } from 'react-dom'
import { PlacementContext } from '../placement'
import type { SpotView } from '../types'

/** 자리가 있으면 그곳(지도 핀 옆)에, 없으면 제자리에 그린다. 지도 위에서 접힌 카드는 이름 꼬리표만 */
export default function Placed(p: {
  spotId: string
  spot: SpotView | undefined
  children: ReactNode
}) {
  const placement = useContext(PlacementContext)
  const { spotId, spot } = p
  useEffect(() => placement.request(spotId, spot), [placement, spotId, spot])
  const slot = placement.slot(spotId, spot)
  if (slot === undefined) return null
  if (slot === null) return p.children
  return createPortal(
    placement.isOpen(spotId) ? (
      p.children
    ) : (
      <button
        type="button"
        className="spot-pin-label"
        aria-expanded={false}
        onClick={() => placement.open(spotId)}
      >
        {spot?.name}
      </button>
    ),
    slot,
  )
}
