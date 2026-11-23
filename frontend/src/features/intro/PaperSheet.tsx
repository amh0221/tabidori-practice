// 종이 일정표(旅のしおり). 한 줄로 쓰면 어드바이저가 칸마다 손글씨로 받아 적고, 칸에 직접 써도 된다
import type { Itinerary, Mode } from './oneLine'
import { EXAMPLE_LINE, MODE_LABEL } from './oneLine'

interface Props {
  line: string
  onLineChange(v: string): void
  value: Itinerary
  onChange(v: Itinerary): void
  filled: boolean
  onFill(): void
  onLaunch(): void
  locked: boolean
}

const MODES: Mode[] = ['walk', 'transit', 'car']

export default function PaperSheet(p: Props) {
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
          <div className="oneline">
            <label className="sr" htmlFor="oneline">
              한 줄로 적기
            </label>
            <input
              id="oneline"
              className="hand"
              value={p.line}
              placeholder={EXAMPLE_LINE}
              disabled={p.locked}
              onChange={(e) => p.onLineChange(e.target.value)}
            />
            <button type="button" className="btn" onClick={p.onFill} disabled={p.locked}>
              적어 줘
            </button>
          </div>

          <label className="q">
            <span className="ql">어디로 떠나요?</span>
            <input
              className="hand reveal r1"
              value={p.value.where}
              disabled={p.locked}
              onChange={(e) => set({ where: e.target.value })}
            />
          </label>
          <label className="q">
            <span className="ql">언제 떠나요?</span>
            <input
              className="hand reveal r2"
              value={p.value.when}
              disabled={p.locked}
              onChange={(e) => set({ when: e.target.value })}
            />
          </label>
          <fieldset className="q">
            <legend className="ql">무엇을 타고 다닐까요?</legend>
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
            <span className="note">
              {p.filled
                ? '어드바이저가 받아 적었어요. 고칠 곳은 고쳐도 돼요.'
                : '한 줄로 써도, 칸마다 써도 돼요.'}
            </span>
            <button type="submit" className="btn launch" disabled={p.locked}>
              접어서 날리기
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
