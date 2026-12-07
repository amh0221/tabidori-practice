// 설계: notes/itinerary-sheet.md
// "언제 떠나요?" — 버튼을 누르면 종이 달력 쪽지가 열린다.
// 쪽지는 body 에 붙인다: 일정표 종이(.paper)는 접기 연출 때문에 clip-path 로 잘려 있어 안에 두면 달력이 잘린다
import { lazy, Suspense, useCallback, useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { formatKoreanDate, fromIso, startOfToday, toIso, upcomingSunday } from './dates'
import './date.css'

const DateSlip = lazy(() => import('./DateSlip'))

interface Props {
  value: string | null
  onChange(iso: string | null): void
  disabled: boolean
  /** 질문 글자의 id — 버튼 이름 앞에 붙는다(칸을 비운 이유도 그 안에 있다) */
  labelledBy: string
}

export default function DateField(p: Props) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null)
  const button = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  const valueId = useId()
  const panelId = useId()

  const today = startOfToday()
  const selected = p.value ? fromIso(p.value) : undefined

  const close = useCallback((focusButton: boolean) => {
    setOpen(false)
    setPos(null)
    if (focusButton) button.current?.focus()
  }, [])

  // 버튼 바로 아래. 화면 아래로 넘치면 위로 연다
  const place = useCallback(() => {
    if (!button.current || !panel.current) return
    const b = button.current.getBoundingClientRect()
    const { offsetWidth: w, offsetHeight: h } = panel.current
    const below = b.bottom + 6
    const top = below + h > window.innerHeight ? Math.max(8, b.top - h - 6) : below
    setPos({ left: Math.max(8, Math.min(b.left, window.innerWidth - w - 8)), top })
  }, [])

  // 열려 있는 동안: 바깥 클릭 · Esc 로 닫고, 창 크기 · 스크롤 · 쪽지 크기(달력을 불러오면 커진다)가 바뀌면 다시 맞춘다
  useEffect(() => {
    if (!open) return
    const onDown = (e: PointerEvent) => {
      const t = e.target as Node
      if (!panel.current?.contains(t) && !button.current?.contains(t)) close(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close(true)
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    window.addEventListener('resize', place)
    window.addEventListener('scroll', place, true)
    const sized = typeof ResizeObserver === 'function' ? new ResizeObserver(place) : null
    if (panel.current) sized?.observe(panel.current)
    place()
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('resize', place)
      window.removeEventListener('scroll', place, true)
      sized?.disconnect()
    }
  }, [open, close, place])

  // 받아 적기가 시작되면(칸이 잠기면) 닫는다 — 고르던 날짜와 받아 적은 날짜가 겹치지 않게.
  // effect 에서 닫으면 한 번 더 그린다 — 잠김이 바뀌는 렌더에서 바로 닫는다(React 의 "props 가 바뀔 때 상태 맞추기")
  const [wasDisabled, setWasDisabled] = useState(p.disabled)
  if (p.disabled !== wasDisabled) {
    setWasDisabled(p.disabled)
    if (p.disabled && open) {
      setOpen(false)
      setPos(null)
    }
  }

  return (
    <>
      <div className="date-row">
        <button
          ref={button}
          type="button"
          className="date-btn"
          aria-labelledby={`${p.labelledBy} ${valueId}`}
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          disabled={p.disabled}
          onClick={() => (open ? close(false) : setOpen(true))}
        >
          <span id={valueId} className={p.value ? undefined : 'placeholder'}>
            {p.value ? formatKoreanDate(p.value) : '날짜 고르기'}
          </span>
        </button>
        {p.value && !p.disabled && (
          <button type="button" className="date-clear" onClick={() => p.onChange(null)}>
            지우기
          </button>
        )}
      </div>

      {open &&
        createPortal(
          <div
            ref={panel}
            id={panelId}
            className="date-slip"
            role="dialog"
            aria-label="떠나는 날 고르기"
            style={pos ? { left: pos.left, top: pos.top } : { visibility: 'hidden' }}
            onKeyDown={(e) => {
              // 쪽지는 body 끝에 붙어 있어, 쪽지 밖으로 나가는 Tab 은 일정표가 아니라 페이지 밖으로 간다.
              // 그때만 닫고 날짜 버튼으로 돌아간다 — 다음 Tab 은 원래 순서(이동수단 칸)로 이어진다.
              // 쪽지 안의 이동(달 넘기기 버튼 ↔ 날짜 칸)은 그대로 둔다
              if (e.key !== 'Tab' || !panel.current) return
              const stops = panel.current.querySelectorAll<HTMLElement>(
                'button:not([disabled]), [tabindex="0"]',
              )
              const edge = e.shiftKey ? stops[0] : stops[stops.length - 1]
              if (!edge || document.activeElement === edge) {
                e.preventDefault()
                close(true)
              }
            }}
          >
            <Suspense fallback={<p className="date-loading">달력을 펼치는 중…</p>}>
              <DateSlip
                today={today}
                suggested={upcomingSunday(today)}
                selected={selected}
                onPick={(d) => {
                  // 고른 날을 다시 누르면 선택이 풀리는데(undefined), 날짜는 [지우기]로만 비운다
                  if (d) p.onChange(toIso(d))
                  close(true)
                }}
              />
            </Suspense>
          </div>,
          document.body,
        )}
    </>
  )
}
