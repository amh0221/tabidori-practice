// 문장을 코드가 만드는 안내. Claude 는 놓을 자리만 정한다 — 설명 한 줄로는 사실을 지어내는 걸 막지 못했다
import type { SpotView } from '../types'

export function ClosureNotice(p: {
  spot: SpotView | undefined
  closure: 'full' | 'partial' | null
}) {
  if (!p.spot || !p.closure) return null
  return (
    <p className="part-notice is-violation" role="note">
      ⚠ {p.spot.name} — {p.closure === 'full' ? '이날 쉬어요' : '이날 일부만 열어요'}
    </p>
  )
}

export function WeatherNotice({ rain }: { rain: boolean }) {
  if (!rain) return null
  return (
    <p className="part-notice" role="note">
      ☂ 이날 비 예보가 있어요. 실외 스팟에 ☂ 표시를 했어요
    </p>
  )
}
