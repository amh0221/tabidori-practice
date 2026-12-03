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
  if (placement.isOpen(spotId)) {
    const close = placement.close
    return createPortal(
      // 카드와 접기 단추를 한 덩어리로 띄운다(어느 쪽에 펼쳐도 단추가 카드 모서리에 붙어 있게)
      <div className="spot-pin-card">
        {p.children}
        {close && (
          <button
            type="button"
            className="spot-pin-close"
            aria-label={`${spot?.name ?? '카드'} 접기`}
            onClick={() => {
              close(spotId)
              // 단추가 사라지면 포커스가 문서 맨 앞으로 튄다 — 접힌 자리의 꼬리표로 옮긴다
              requestAnimationFrame(() =>
                slot.querySelector<HTMLElement>('.spot-pin-label')?.focus(),
              )
            }}
          >
            ×
          </button>
        )}
      </div>,
      slot,
    )
  }
  const tag = placement.tag?.(spotId)
  return createPortal(
    tag ? (
      // 가까운 핀 묶음의 대표 — 누르면 그곳들이 풀릴 만큼 지도를 확대한다
      <button type="button" className="spot-pin-label is-group" onClick={tag.onPress}>
        {spot?.name} 외 {tag.more}곳
      </button>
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
