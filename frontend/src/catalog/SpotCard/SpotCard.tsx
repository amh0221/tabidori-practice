import type { SpotView } from '../types'

export default function SpotCard(p: {
  spot: SpotView | undefined
  reason: string
  closure: 'full' | 'partial' | null
  rain: boolean
  onAdd?: () => void
}) {
  // 서버가 없는 스팟을 걸러 보낸다. 그래도 빠지면 id 를 보이지 않고 조용히 비운다
  if (!p.spot) return <div className="part-card is-missing">스팟 정보를 불러오지 못했어요</div>
  return (
    <article className="part-card">
      {p.spot.photoUrl ? (
        <img className="part-photo" src={p.spot.photoUrl} alt="" />
      ) : (
        <div className="part-photo" aria-hidden="true" lang="ja">
          {p.spot.nameJa}
        </div>
      )}
      <h3 className="part-card-name">{p.spot.name}</h3>
      {/* 휴무 · 비는 코드가 채운 사실이다 — Claude 의 문장이 아니다 */}
      {p.closure && (
        <span className="part-badge is-violation">
          ⚠ {p.closure === 'full' ? '이날 휴무' : '일부 휴무'}
        </span>
      )}
      {p.rain && !p.spot.indoor && <span className="part-badge">☂ 실외</span>}
      <p className="part-reason">{p.reason}</p>
      {p.onAdd && (
        <button type="button" className="part-button" onClick={p.onAdd}>
          담기
        </button>
      )}
    </article>
  )
}
