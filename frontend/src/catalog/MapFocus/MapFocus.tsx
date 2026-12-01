import { useContext, useEffect } from 'react'
import { MapFocusContext } from './context'

// 화면에는 아무것도 그리지 않는다 — 지도를 움직이는 신호만
export default function MapFocus({ spotId }: { spotId: string }) {
  const focus = useContext(MapFocusContext)
  useEffect(() => {
    if (spotId) focus(spotId)
  }, [spotId, focus])
  return null
}
