// 설계: notes/itinerary-sheet.md
// 종이 일정표(旅のしおり). 한 줄로 쓰면 어드바이저가 칸마다 손글씨로 받아 적고, 칸에서 직접 골라도 된다
import type { Area } from '../../api/client'
import DateField from '../../ui/date/DateField'
import type { FieldNotes, Itinerary, Mode } from './oneLine'
import { EXAMPLE_LINE, MODE_LABEL } from './oneLine'
import Stamp from './Stamp'

interface Props {
  line: string
  onLineChange(v: string): void
  value: Itinerary
  onChange(v: Itinerary): void
  /** 서버 지역 목록. 불러오는 중이면 null */
  areas: readonly Area[] | null
  /** 칸을 비운 이유. 그 칸의 질문 옆에 작게 보인다 */
  notes: FieldNotes
  filled: boolean
  /** [접어서 날리기]를 눌러 소인이 찍혔나 */
  stamped: boolean
  /** 이번 편지에 붙일 우표 그림 */
  stamp: number
  reading: 'idle' | 'busy' | 'error'
  onFill(): void
  onLaunch(): void
  locked: boolean
}

const MODES: Mode[] = ['walk', 'transit', 'car']

function Note({ id, text }: { id: string; text?: string }) {
  return text ? (
    <em id={id} className="field-note">
      {text}
    </em>
  ) : null
}

export default function PaperSheet(p: Props) {
  const busy = p.reading === 'busy'
  const set = (patch: Partial<Itinerary>) => p.onChange({ ...p.value, ...patch })
  const toggle = (m: Mode) =>
    set({
      modes: p.value.modes.includes(m)
        ? p.value.modes.filter((x) => x !== m)
        : [...p.value.modes, m],
    })

  return (
    <div className="paper-wrap">
      <div className="paper">
        <div className="crease" />
        <form
          className="sheet"
          aria-label="여행 일정표"
          onSubmit={(e) => {
            e.preventDefault()
            if (!p.locked) p.onLaunch()
          }}
        >
          <h1>
            旅のしおり <small>여행 일정표</small>
          </h1>
          {/* 지역을 고르면 우표가 붙고, 날리는 순간 소인이 찍힌다 — 도착한 대화 패널에 같은 우표가 있다 */}
          <Stamp
            area={p.value.area}
            kind={p.stamp}
            affixed={!!p.value.area}
            postmarked={p.stamped}
            hit
          />
          <div className="oneline">
            <label className="sr" htmlFor="oneline">
              한 줄로 적기
            </label>
            <input
              id="oneline"
              className="hand"
              value={p.line}
              placeholder={EXAMPLE_LINE}
              disabled={p.locked || busy}
              onChange={(e) => p.onLineChange(e.target.value)}
            />
            <button type="button" className="btn" onClick={p.onFill} disabled={p.locked || busy}>
              {busy ? '받아 적는 중…' : '적어 줘'}
            </button>
          </div>

          {/* 하나만 고르므로 라디오. 방향키로 옮겨 다닌다 */}
          {/* 이유 메모는 legend 안에 있어 질문과 함께 읽힌다 — describedby 를 또 걸면 두 번 읽는다 */}
          <fieldset className="q">
            <legend className="ql">
              어디로 떠나요? <Note id="note-area" text={p.notes.area} />
            </legend>
            <div className="modes reveal r1">
              {p.areas === null && <span className="note">지역을 불러오는 중…</span>}
              {p.areas?.map((a) => (
                <label key={a.name} className="mode">
                  <input
                    type="radio"
                    name="area"
                    className="sr"
                    value={a.name}
                    checked={p.value.area === a.name}
                    disabled={p.locked || busy}
                    onChange={() => set({ area: a.name })}
                  />
                  <i aria-hidden="true" />
                  {a.name}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="q">
            <span className="ql" id="q-date">
              언제 떠나요? <Note id="note-date" text={p.notes.date} />
            </span>
            <div className="reveal r2">
              <DateField
                value={p.value.date}
                onChange={(date) => set({ date })}
                disabled={p.locked || busy}
                labelledBy="q-date"
              />
            </div>
          </div>
          <fieldset className="q">
            <legend className="ql">
              무엇을 타고 다닐까요? <Note id="note-modes" text={p.notes.modes} />
            </legend>
            <div className="modes">
              {MODES.map((m) => (
                <button
                  key={m}
                  type="button"
                  className="mode"
                  aria-pressed={p.value.modes.includes(m)}
                  disabled={p.locked}
                  onClick={() => toggle(m)}
                >
                  <i aria-hidden="true" />
                  {MODE_LABEL[m]}
                </button>
              ))}
            </div>
          </fieldset>
          <label className="q">
            <span className="ql">하고 싶은 것</span>
            <input
              className="hand reveal r4"
              value={p.value.wish}
              disabled={p.locked}
              onChange={(e) => set({ wish: e.target.value })}
            />
          </label>

          <div className="foot">
            <span className="note" role="status">
              {p.reading === 'error'
                ? '지금은 받아 적을 수 없어요. 칸에서 직접 골라 주세요.'
                : p.filled
                  ? '어드바이저가 받아 적었어요. 고칠 곳은 고쳐도 돼요.'
                  : '한 줄로 써도, 칸마다 골라도 돼요.'}
            </span>
            <button type="submit" className="btn launch" disabled={p.locked || busy}>
              접어서 날리기
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
