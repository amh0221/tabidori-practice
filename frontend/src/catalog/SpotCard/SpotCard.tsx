import { useContext, useRef } from 'react'
import { TrayContext } from '../tray'
import type { SpotView } from '../types'

export default function SpotCard(p: {
  spotId?: string
  spot: SpotView | undefined
  reason: string
  closure: 'full' | 'partial' | null
  rain: boolean
  onAdd?: () => void
}) {
  const tray = useContext(TrayContext)
  const card = useRef<HTMLElement>(null)
  // 서버가 없는 스팟을 걸러 보낸다. 그래도 빠지면 id 를 보이지 않고 조용히 비운다
  if (!p.spot) return <div className="part-card is-missing">스팟 정보를 불러오지 못했어요</div>
  // 트레이가 있으면(착지 화면) [담기]는 언제나 — 담기는 사용자의 기본 동작이라 Claude 가 붙이길 기다리지 않는다
  const id = p.spotId
  const added = !!(tray && id && tray.has(id))
  const canAdd = !!(tray && id) || !!p.onAdd
  // 지도 위 카드는 바깥 종이(.spot-pin-card)째 날아간다 — 안쪽만 떠 가면 글꼴 · 테이프가 빠진다
  const add = () =>
    tray && id
      ? tray.add(id, card.current?.closest<HTMLElement>('.spot-pin-card') ?? card.current)
      : p.onAdd?.()
  return (
    <article className="part-card" ref={card}>
      {p.spot.photoUrl ? (
        <img className="part-photo" src={p.spot.photoUrl} alt="" />
      ) : (
        <div className="part-photo" aria-hidden="true" lang="ja">
          {p.spot.nameJa}
        </div>
      )}
      <h3 className="part-card-name">{p.spot.name}</h3>
      {/* 팀이 조사하지 않은 곳 — 영업시간 · 입장료를 우리가 확인하지 않았다는 표시 */}
      {p.spot.aiPick && <span className="part-badge is-ai">AI 추천</span>}
      {/* 휴무 · 비는 코드가 채운 사실이다 — Claude 의 문장이 아니다 */}
      {p.closure && (
        <span className="part-badge is-violation">
          ⚠ {p.closure === 'full' ? '이날 휴무' : '일부 휴무'}
        </span>
      )}
      {p.rain && !p.spot.indoor && <span className="part-badge">☂ 실외</span>}
      <p className="part-reason">{p.reason}</p>
      {added ? (
        <button type="button" className="part-button" aria-pressed="true" disabled>
          담음 ✓
        </button>
      ) : (
        canAdd && (
          <button type="button" className="part-button" onClick={add}>
            담기
          </button>
        )
      )}
    </article>
  )
}
