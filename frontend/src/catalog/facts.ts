// 서버가 데이터 모델에 넣은 사실을 읽는다. 문장은 부품이 만들고 Claude 는 쓰지 않는다
import { getPath } from '../renderer/surfaceState'
import type { Facts, SpotView } from './types'

export function factsOf(data: unknown): Required<Facts> {
  const f = getPath(data, '/facts') as Partial<Facts> | undefined
  return { closures: f?.closures ?? {}, weather: f?.weather ?? null }
}

export const spotOf = (data: unknown, id: string) =>
  getPath(data, `/spots/${id}`) as SpotView | undefined

/** 화면에 알릴 휴무. 배지 중 red(전면) · orange(일부)만 안내한다 */
export function closureOf(facts: Required<Facts>, id: string): 'full' | 'partial' | null {
  const badge = facts.closures[id]
  return badge === 'red' ? 'full' : badge === 'orange' ? 'partial' : null
}
