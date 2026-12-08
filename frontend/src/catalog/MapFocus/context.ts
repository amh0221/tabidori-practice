import { createContext } from 'react'

/** 지도 쪽이 넣어 준다. 종이새를 그 스팟으로 보낸다 */
export const MapFocusContext = createContext<(spotId: string) => void>(() => {})
