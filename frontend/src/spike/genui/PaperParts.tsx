// 두 방식이 같이 쓰는 종이 부품(모양만). 값은 받아서 그리기만 한다 — 비교는 "무엇을 어떻게 놓느냐"만 본다
import { useState } from 'react'
import DateField from '../../features/intro/DateField'
import type { SpotInfo } from './data'
import './parts.css'

export function NoteView({ text, tone }: { text: string; tone?: 'info' | 'caution' | null }) {
  return <p className={`gp-note ${tone === 'caution' ? 'caution' : ''}`}>{text}</p>
}

export function SpotCardView(p: {
  spot: SpotInfo | undefined
  spotId: string
  reason: string
  closed: boolean
  rain: boolean
  onAdd?: () => void
}) {
  if (!p.spot) return <div className="gp-card missing">없는 스팟: {p.spotId}</div>
  return (
    <article className="gp-card">
      <div className="gp-photo" aria-hidden="true">
        {p.spot.nameJa}
      </div>
      <h3>{p.spot.name}</h3>
      {/* 사실(휴무 · 비)은 코드가 채운 값 — Claude 의 문장이 아니다 */}
      {p.closed && <span className="gp-badge bad">⚠ 이날 휴무</span>}
      {p.rain && !p.spot.indoor && <span className="gp-badge">☂ 실외</span>}
      <p className="gp-reason">{p.reason}</p>
      {p.onAdd && (
        <button type="button" className="gp-btn" onClick={p.onAdd}>
          담기
        </button>
      )}
    </article>
  )
}

export function ChoiceChipsView(p: {
  question: string
  options: string[]
  onChoose: (v: string) => void
}) {
  const [picked, setPicked] = useState<string | null>(null)
  return (
    <fieldset className="gp-chips">
      <legend>{p.question}</legend>
      {p.options.map((o) => (
        <button
          key={o}
          type="button"
          aria-pressed={picked === o}
          onClick={() => {
            setPicked(o)
            p.onChoose(o)
          }}
        >
          {o}
        </button>
      ))}
    </fieldset>
  )
}

export function DateAskView(p: { question: string; onPick: (iso: string) => void }) {
  const [value, setValue] = useState<string | null>(null)
  return (
    <div className="gp-date">
      <span id="gp-date-q">{p.question}</span>
      <DateField
        value={value}
        disabled={false}
        labelledBy="gp-date-q"
        onChange={(iso) => {
          setValue(iso)
          if (iso) p.onPick(iso)
        }}
      />
    </div>
  )
}

export function MapFocusView({ spot }: { spot: SpotInfo | undefined }) {
  // 실제로는 종이새가 그 핀으로 날아간다. 스파이크에서는 표시만
  return <p className="gp-focus">🕊 종이새 → {spot?.name ?? '없는 스팟'}</p>
}
