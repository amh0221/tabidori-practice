// 스팟 카드를 어디에 그릴지 — 화면(기능) 쪽이 넣어 준다. 부품은 지도를 모른다(DOM 자리만 받는다)
import { createContext } from 'react'
import type { SpotView } from './types'

export interface Placement {
  /** 그 스팟의 자리를 만들어 달라고 한다. 좌표가 없거나 지도가 없으면 아무 일도 하지 않는다 */
  request(spotId: string, spot: SpotView | undefined): void
  /**
   * 카드를 그릴 곳.
   * - HTMLElement: 그 안에 그린다(지도 핀 옆)
   * - null: 제자리(대화 패널 · 갤러리)
   * - undefined: 자리를 만드는 중 — 잠깐 그리지 않는다(패널에 떴다가 지도로 튀지 않게)
   */
  slot(spotId: string, spot: SpotView | undefined): HTMLElement | null | undefined
  /** 자리(지도)에 놓인 카드가 펼쳐져 있나. 접힌 카드는 이름 꼬리표만 보인다 — 핀에 붙은 카드는 한 번에 하나 */
  isOpen(spotId: string): boolean
  /** 그 카드를 펼친다(다른 카드는 접힌다) */
  open(spotId: string): void
  /** 펼친 카드를 접는다 — 지도를 한눈에 보고 싶을 때. 없으면 접기 단추를 그리지 않는다 */
  close?(spotId: string): void
  /**
   * 접힌 카드의 꼬리표를 다르게 쓸 때. 가까운 핀이 묶이면 대표 꼬리표가 "이름 외 n곳"이 되고 누르면 그곳들을 보인다.
   * 없거나 null 이면 이름 그대로, 누르면 펼친다
   */
  tag?(spotId: string): { more: number; onPress: () => void } | null
}

/** 기본값은 "언제나 제자리" — 갤러리 · 테스트는 넣지 않아도 된다 */
export const PlacementContext = createContext<Placement>({
  request: () => {},
  slot: () => null,
  isOpen: () => true,
  open: () => {},
})
