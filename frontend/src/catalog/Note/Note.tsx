import { STICKERS } from '../stickers'
import type { Sticker } from '../types'

export default function Note(p: {
  text: string
  tone: 'info' | 'caution'
  sticker: Sticker | null
}) {
  return (
    <p className={`part-note${p.tone === 'caution' ? ' is-caution' : ''}`}>
      {/* caution 은 위반 색을 쓰지 않는다 — 빨강은 휴무 · 위반 사실 전용이다 */}
      {p.tone === 'caution' && <span aria-hidden="true">※ </span>}
      {p.text}
      {p.sticker && (
        <img className="part-sticker" src={STICKERS[p.sticker].src} alt="" aria-hidden="true" />
      )}
    </p>
  )
}
