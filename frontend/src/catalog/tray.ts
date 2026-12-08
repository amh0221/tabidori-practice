// 스팟 카드의 [담기]가 부르는 곳 — 화면(착지) 쪽이 넣어 준다. 부품은 트레이 API 를 모른다
import { createContext } from 'react'

export interface TrayActions {
  /** 이미 담았나 — 카드가 [담기] 대신 「담음 ✓」을 보인다 */
  has(spotId: string): boolean
  /** 담는다. from 은 누른 카드 — 그 자리에서 트레이 집게로 날아간다 */
  add(spotId: string, from: HTMLElement | null): void
}

/** 없으면(갤러리 · 테스트) 카드는 부품 이벤트(onAdd)를 그대로 쓴다 */
export const TrayContext = createContext<TrayActions | null>(null)
