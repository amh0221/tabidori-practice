// 설계: notes/tray.md
// 노끈과 집게 트레이 — 화면 아래 종이 벽에 노끈을 걸고, 담은 곳을 순서대로 집게로 건다(시안 12/01)
import { type RefObject, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { formatKoreanDate } from '../../ui/date/dates'
import type { Landed, Tray as TrayState } from './useTray'

// 걸린 종이의 크기 · 간격(px). 넘치면 가로로 넘긴다
const CARD_W = 156
const GAP = 32
const PAD = 44
// 노끈 — 양 끝 높이와 가운데로 처지는 깊이
const LINE_Y = 30
const SAG = 18
// 걸린 종이의 기울기. 이름을 읽어야 해서 ±2도 안에서만
const TILT = [-1.6, 1.2, -0.8, 1.8, -1.2, 0.6, -1.9, 1.4, -0.5, 1]

/** 노끈 위 x 에서의 높이 — 양 끝이 LINE_Y, 가운데가 가장 처진다 */
const sagAt = (x: number, length: number) => {
  const t = Math.min(Math.max(x / length, 0), 1)
  return LINE_Y + SAG * 4 * t * (1 - t)
}

export default function Tray(p: {
  tray: TrayState
  reduced: boolean
  area: string | null
  date: string | null
  /** 접혀 있나 — 요약 · [검증하기] 띠만 남는다 */
  folded: boolean
  onFold: (folded: boolean) => void
}) {
  const { items, notice, landed } = p.tray
  const wall = useRef<HTMLDivElement>(null)
  const line = useRef<HTMLOListElement>(null)
  const [width, setWidth] = useState(0)
  const [dragged, setDragged] = useState<string | null>(null)
  // 방금 날아와 걸리는 중인 곳 — 위에서 떨어져 집게에 물린다
  const [hanging, setHanging] = useState<string | null>(null)

  // 마우스 휠(위아래)로도 옆으로 넘긴다 — 걸린 종이가 넘칠 때만. 트랙패드 가로 밀기는 그대로
  useLayoutEffect(() => {
    const el = wall.current
    if (!el) return
    const onWheel = (e: WheelEvent) => {
      if (el.scrollWidth <= el.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return
      e.preventDefault()
      el.scrollLeft += e.deltaY
    }
    // passive 가 아니어야 막을 수 있다(React 의 onWheel 은 passive)
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [])

  // 벽 폭에 맞춰 노끈 길이를 정한다(종이가 많으면 그보다 길어지고 가로로 넘긴다)
  useLayoutEffect(() => {
    const el = wall.current
    if (!el) return
    // 벽 폭은 창 크기를 따라서만 바뀐다(전체 폭 · 오른쪽 요약은 고정 폭)
    const measure = () => setWidth(el.clientWidth)
    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [])
  const length = Math.max(width, PAD * 2 + items.length * (CARD_W + GAP) - GAP)
  const xOf = (i: number) => PAD + i * (CARD_W + GAP)

  const count = items.length
  const flying = landed && landed.from && !p.reduced ? landed.placeId : null
  const hint = !p.date
    ? '날짜를 먼저 선택해주세요'
    : count === 0
      ? '담은 곳이 하루에 되는지 확인해요'
      : `${formatKoreanDate(p.date)} — 하루에 되는지 확인해요`

  return (
    <section className={`tray${p.folded ? ' is-folded' : ''}`} aria-label="담은 곳">
      {/* 접기 손잡이 — 벽 위 가장자리의 탭 */}
      <button
        type="button"
        className="tray-fold"
        aria-expanded={!p.folded}
        aria-controls="tray-wall"
        onClick={() => p.onFold(!p.folded)}
      >
        {p.folded ? '▴ 담은 곳 펼치기' : '▾ 접기'}
      </button>
      <div ref={wall} id="tray-wall" className="tray-wall" hidden={p.folded}>
        <div className="tray-line" style={{ width: length }}>
          {/* 노끈 — 새로 걸리면 한 번 처졌다 멈춘다(계속 흔들지 않는다) */}
          <svg
            key={landed ? `sag-${landed.placeId}` : 'still'}
            className={`tray-string${landed && !p.reduced ? ' is-sag' : ''}`}
            width={length}
            height={LINE_Y + SAG + 12}
            aria-hidden="true"
          >
            <path d={`M14 ${LINE_Y} Q${length / 2} ${LINE_Y + SAG * 2} ${length - 14} ${LINE_Y}`} />
            <circle cx={12} cy={LINE_Y} r={10} />
            <circle cx={length - 12} cy={LINE_Y} r={10} />
          </svg>
          {count === 0 ? (
            <p className="tray-empty">카드의 [담기]로 여기에 걸어 두세요</p>
          ) : (
            <ol ref={line} className="tray-items">
              {items.map((it, i) => {
                const x = xOf(i)
                const top = sagAt(x + CARD_W / 2, length) - 6
                const classes = ['tray-card', it.is_curated ? 'is-curated' : '']
                if (flying === it.place_id) classes.push('is-arriving')
                if (hanging === it.place_id) classes.push('is-hanging')
                if (dragged === it.place_id) classes.push('is-dragging')
                return (
                  <li
                    key={it.place_id}
                    data-place-id={it.place_id}
                    className={classes.join(' ')}
                    style={{
                      left: x,
                      top,
                      width: CARD_W,
                      ['--tilt' as string]: `${TILT[i % TILT.length]}deg`,
                    }}
                    draggable
                    onDragStart={(e) => {
                      setDragged(it.place_id)
                      e.dataTransfer.effectAllowed = 'move'
                    }}
                    onDragEnd={() => setDragged(null)}
                    onDragOver={(e) => {
                      if (dragged) e.preventDefault()
                    }}
                    onDrop={(e) => {
                      e.preventDefault()
                      if (dragged && dragged !== it.place_id) void p.tray.move(dragged, i)
                      setDragged(null)
                    }}
                    onAnimationEnd={() => hanging === it.place_id && setHanging(null)}
                  >
                    <span className="tray-clip" aria-hidden="true" />
                    {/* 사진 자리 — 사진 소스가 붙기 전까지는 현지 표기를 크게(지도 카드와 같다) */}
                    <div className="tray-photo" aria-hidden="true">
                      <span lang="ja">{it.name_ja ?? it.name}</span>
                    </div>
                    <span className="tray-num" aria-hidden="true">
                      {i + 1}
                    </span>
                    <p className="tray-name">
                      <span className="sr">{i + 1}번째 </span>
                      {it.name}
                    </p>
                    <p className="tray-meta">
                      머무는 시간 {it.dwell_min ?? 60}분
                      {it.is_curated && <span className="tray-curated">조사한 곳</span>}
                    </p>
                    <span className="tray-tools">
                      {/* 끌기가 안 되는 손(키보드 · 화면 읽기)을 위한 옮기기 */}
                      <button
                        type="button"
                        aria-label={`${it.name} 앞으로`}
                        disabled={i === 0}
                        onClick={() => void p.tray.move(it.place_id, i - 1)}
                      >
                        ‹
                      </button>
                      <button
                        type="button"
                        aria-label={`${it.name} 뒤로`}
                        disabled={i === count - 1}
                        onClick={() => void p.tray.move(it.place_id, i + 1)}
                      >
                        ›
                      </button>
                      <button
                        type="button"
                        aria-label={`${it.name} 빼기`}
                        onClick={() => void p.tray.remove(it.place_id)}
                      >
                        ×
                      </button>
                    </span>
                  </li>
                )
              })}
            </ol>
          )}
        </div>
      </div>

      {/* 오른쪽 끝 — 요약 · [검증하기](시안 12/01). 검증은 다음 단계에서 붙는다 */}
      <div className="tray-side">
        <p className="tray-summary">
          {p.area ?? '여행'} · <strong>{count}</strong>곳
        </p>
        <p className="tray-hint">{hint}</p>
        <button type="button" className="btn tray-verify" disabled>
          검증하기
        </button>
        {/* 늘 붙여 둔 알림 자리 — 글이 바뀌면 읽힌다. 대화 패널의 상태(role=status)와 겹치지 않게 aria-live 만 */}
        <p className="tray-notice" aria-live="polite">
          {notice}
        </p>
      </div>

      {landed && (
        <Flight
          key={landed.placeId}
          landed={p.reduced ? { ...landed, from: null } : landed}
          line={line}
          onDone={() => {
            if (landed.from && !p.reduced) setHanging(landed.placeId)
            p.tray.done()
          }}
        />
      )}
    </section>
  )
}

/** 누른 카드가 그 모양 그대로 집게 자리로 날아가며 작아진다. 자리를 모르거나 동작 줄이기면 바로 끝 */
function Flight({
  landed,
  line,
  onDone,
}: {
  landed: Landed
  line: RefObject<HTMLOListElement | null>
  onDone: () => void
}) {
  const ghost = useRef<HTMLDivElement>(null)
  const done = useRef(onDone)
  useLayoutEffect(() => {
    done.current = onDone
  })
  useLayoutEffect(() => {
    const { from, look, placeId } = landed
    const target = line.current?.querySelector<HTMLElement>(
      `[data-place-id="${CSS.escape(placeId)}"]`,
    )
    const el = ghost.current
    if (!from || !target || !el || !el.animate) return done.current()
    if (look) {
      // 지도 카드의 모양(손글씨 · 테이프)은 핀(.spot-pin) 안에서만 입혀진다 — 같은 껍데기를 씌워 띄운다
      const shell = document.createElement('div')
      shell.className = 'spot-pin tray-flight-shell'
      shell.append(look)
      el.append(shell)
    }
    // 담고 나면 지도 카드가 가려지지 않게 날아가는 쪽 위로 트레이 칸을 보이게 둔다
    target.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    const to = target.getBoundingClientRect()
    const dx = to.left + to.width / 2 - (from.left + from.width / 2)
    const dy = to.top + to.height / 2 - (from.top + from.height / 2)
    // 시안: 포물선으로 날아가며 반쯤 작아지고, 집게 앞에서 사라진 뒤 진짜 종이가 걸린다
    const run = el.animate(
      [
        { transform: 'translate(0, 0) scale(1) rotate(-2deg)', opacity: 1 },
        {
          transform: `translate(${dx * 0.45}px, ${dy * 0.45 - 80}px) scale(0.75) rotate(2deg)`,
          opacity: 1,
          offset: 0.5,
        },
        { transform: `translate(${dx}px, ${dy}px) scale(0.5) rotate(4deg)`, opacity: 0 },
      ],
      { duration: 750, easing: 'cubic-bezier(0.5, 0, 0.6, 1)', fill: 'forwards' },
    )
    run.onfinish = () => done.current()
    return () => run.cancel()
  }, [landed, line])
  if (!landed.from) return null
  return createPortal(
    <div
      ref={ghost}
      className="tray-flight"
      aria-hidden="true"
      style={{
        left: landed.from.left,
        top: landed.from.top,
        width: landed.from.width,
        height: landed.from.height,
      }}
    />,
    document.body,
  )
}
