// 설계: notes/itinerary-sheet.md
// "언제 떠나요?" — 버튼을 누르면 종이 달력 쪽지가 열린다.
// 쪽지는 body 에 붙인다: 일정표 종이(.paper)는 접기 연출 때문에 clip-path 로 잘려 있어 안에 두면 달력이 잘린다
import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { DayPicker } from 'react-day-picker'
import { ko } from 'react-day-picker/locale'
import 'react-day-picker/style.css'
import { formatKoreanDate, fromIso, startOfToday, toIso, upcomingSunday } from './dates'

interface Props {
  value: string | null
  onChange(iso: string | null): void
  disabled: boolean
  /** 질문 글자의 id — 버튼 이름 앞에 붙는다 */
  labelledBy: string
  describedBy?: string
}

export default function DateField(p: Props) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null)
  const button = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  const valueId = useId()
  const panelId = useId()

  const today = startOfToday()
  const sunday = upcomingSunday(today)
  const selected = p.value ? fromIso(p.value) : undefined

  const close = (focusButton: boolean) => {
    setOpen(false)
    if (focusButton) button.current?.focus()
  }

  // 버튼 바로 아래. 화면 아래로 넘치면 위로 연다
  useLayoutEffect(() => {
    if (!open || !button.current || !panel.current) return
    const b = button.current.getBoundingClientRect()
    const h = panel.current.offsetHeight
    const below = b.bottom + 6
    const top = below + h > window.innerHeight ? Math.max(8, b.top - h - 6) : below
    setPos({ left: Math.min(b.left, window.innerWidth - panel.current.offsetWidth - 8), top })
  }, [open])

  // 바깥을 누르거나 Esc 면 닫는다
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
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <>
      <div className="date-row">
        <button
          ref={button}
          type="button"
          className="date-btn hand"
          aria-labelledby={`${p.labelledBy} ${valueId}`}
          aria-describedby={p.describedBy}
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          disabled={p.disabled}
          onClick={() => setOpen((o) => !o)}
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
          >
            <DayPicker
              mode="single"
              locale={ko}
              weekStartsOn={1}
              autoFocus
              selected={selected}
              defaultMonth={selected ?? sunday}
              startMonth={today}
              disabled={{ before: today }}
              modifiers={{ suggested: sunday }}
              modifiersClassNames={{ suggested: 'suggested' }}
              onSelect={(d) => {
                // 고른 날을 다시 누르면 선택이 풀리는데(undefined), 날짜는 [지우기]로만 비운다
                if (d) p.onChange(toIso(d))
                close(true)
              }}
            />
          </div>,
          document.body,
        )}
    </>
  )
}
