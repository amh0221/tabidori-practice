// 착지 직후 장면: 선회해 온 종이새가 접힌 종이가 되어 대화 패널로 펼쳐지고, Claude가 짠 첫 화면이 놓인다.
// 말 · 선택 칩은 패널에, 스팟 카드는 지도의 그 핀 옆 메모지로(펼친 카드는 한 번에 하나). 새는 첫 카드를 놓으러 간다
import { AnimatePresence, motion } from 'motion/react'
import { type RefObject, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { MapFocusContext } from '../../catalog/MapFocus/context'
import { type Placement, PlacementContext } from '../../catalog/placement'
import { registry } from '../../catalog/registry'
import { CATALOG_ID } from '../../catalog/types'
import type { Inset, MapView } from '../../map/loader'
import Screen from '../../renderer/Screen'
import type { FirstView } from '../../stream/useFirstView'
import { formatKoreanDate } from '../../ui/date/dates'
import { MODE_LABEL, type Itinerary } from './oneLine'
import { useSpotPins } from './useSpotPins'
import './landing.css'

// 지도를 가리는 몫 — 대화 패널(오른쪽) · 조건 칩(위). 핀 위에 얹히는 메모 카드(폭 200 · 높이 약 230)도
// 화면 안에 들어오게 위쪽은 카드 높이, 좌우는 카드 반 폭을 더 비운다. 패널 폭은 landing.css 의 .advisor 와 맞춘다
const INSET: Inset = { top: 300, right: 420 + 110, bottom: 56, left: 48 + 110 }

/** 종이새 모양(정면 실루엣). 접힌 선은 잉크 남색 — 시작 연출의 새와 같은 색 */
function PaperBird({ size }: { size: number }) {
  return (
    <svg width={size} height={size * 0.75} viewBox="0 0 64 48" aria-hidden="true">
      <path d="M2 30 L62 4 L36 44 L30 30 Z" className="paper-bird-body" />
      <path d="M30 30 L62 4" className="paper-bird-crease" />
    </svg>
  )
}

// 편지처럼 세 번 접힌 종이를 연다: 가운데 칸이 놓이고 → 위 칸이 젖혀 올라가고 → 아래 칸이 내려온다
const UNFOLD = { land: 0.18, top: 0.3, gap: 0.06, bottom: 0.3 }
const UNFOLD_TOTAL = UNFOLD.land + UNFOLD.top + UNFOLD.gap + UNFOLD.bottom
function Flap(p: { edge: 'top' | 'bottom'; delay: number; duration: number }) {
  // 접힌 상태: 가운데 칸 위로 180° 넘어가 뒷면이 보인다
  return (
    <motion.div
      className={`unfold-flap is-${p.edge}`}
      initial={{ rotateX: p.edge === 'top' ? -180 : 180 }}
      animate={{ rotateX: 0 }}
      transition={{ duration: p.duration, delay: p.delay, ease: [0.3, 0, 0.2, 1] }}
    >
      <span className="unfold-face" />
      <span className="unfold-face is-back" />
    </motion.div>
  )
}
function Unfold() {
  return (
    <motion.div
      className="advisor-unfold"
      aria-hidden="true"
      initial={{ scale: 0.3, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ duration: UNFOLD.land, ease: 'easeOut' }}
    >
      <Flap edge="top" delay={UNFOLD.land} duration={UNFOLD.top} />
      <div className="unfold-middle" />
      <Flap edge="bottom" delay={UNFOLD.land + UNFOLD.top + UNFOLD.gap} duration={UNFOLD.bottom} />
    </motion.div>
  )
}

/** 패널에서 나와 카드 자리로 날아간다. 카메라가 핀들을 다 맞춘 뒤(FIT_MS) 자리를 잰다 */
const FIT_MS = 700
function BirdToCard(p: { from: RefObject<HTMLElement | null>; target: HTMLElement }) {
  const [path, setPath] = useState<{ x0: number; y0: number; x1: number; y1: number } | null>(null)
  useEffect(() => {
    const t = window.setTimeout(() => {
      const a = p.from.current?.getBoundingClientRect()
      const b = p.target.getBoundingClientRect()
      setPath({
        x0: a ? a.left + 24 : window.innerWidth - 200,
        y0: a ? a.top + 24 : 80,
        x1: b.left - 18,
        y1: b.top - 22,
      })
    }, FIT_MS)
    return () => window.clearTimeout(t)
  }, [p.from, p.target])
  if (!path) return null
  return (
    <motion.div
      className="paper-bird"
      initial={{ x: path.x0, y: path.y0, scale: 0.4, opacity: 0 }}
      // 날아가 카드 옆에 잠깐 앉았다가 사라진다(카드를 "놓은" 뒤). 계속 남으면 지도를 가린다
      animate={{ x: path.x1, y: path.y1, scale: 0.6, opacity: [0, 1, 1, 0] }}
      transition={{
        x: { duration: 0.8, ease: 'easeInOut' },
        y: { duration: 0.8, ease: 'easeInOut' },
        opacity: { duration: 2, times: [0, 0.1, 0.75, 1] },
      }}
    >
      <PaperBird size={48} />
    </motion.div>
  )
}

export default function Landing(p: {
  trip: Itinerary
  view: FirstView
  map: MapView | null
  reduced: boolean
  /** 종이새가 패널 자리에 닿았나 — 닿으면 종이를 편다. 동작 줄이기면 처음부터 true */
  arrived: boolean
  onRetry: () => void
  onRestart: () => void
}) {
  const opened = p.reduced || p.arrived
  // 펼친 카드 — 사용자가 고른 것(꼬리표 · 점) > 지도 초점 부품(MapFocus)이 가리킨 것 > 처음 꽂힌 핀
  const [picked, setPicked] = useState<string | null>(null)
  const { placement: pinPlacement, pins, clear } = useSpotPins(p.map, INSET, opened, setPicked)
  const panel = useRef<HTMLElement>(null)

  const [focused, setFocused] = useState<string | null>(null)
  const first = Object.keys(pins).find((k) => pins[k]) // 꽂힌 순서대로 쌓인다
  const openId = picked ?? (focused && pins[focused] ? focused : null) ?? first ?? null
  const placement: Placement = useMemo(
    () => ({ ...pinPlacement, isOpen: (id) => id === openId, open: setPicked }),
    [pinPlacement, openId],
  )
  // 새는 처음 펼쳐진 카드에만 간다(사용자가 다른 카드를 열 때는 날지 않는다)
  const [birdTo, setBirdTo] = useState<HTMLElement | null>(null)
  const openEl = (openId && pins[openId]?.el) || null
  if (!birdTo && !picked && openEl) setBirdTo(openEl)

  // 패널이 열린 뒤에는 지도를 손으로 움직인다(연출 중에는 막아 둔다)
  useEffect(() => {
    if (!opened) return
    p.map?.setInteractive(true)
    return () => p.map?.setInteractive(false)
  }, [p.map, opened])

  const restart = useCallback(() => {
    clear()
    p.onRestart()
  }, [clear, p])

  const date = p.trip.date ? formatKoreanDate(p.trip.date) : '날짜 미정'
  const tags = [p.trip.area ?? '', date, p.trip.modes.map((m) => MODE_LABEL[m]).join(' · ')]
  const waiting = p.view.status === 'streaming' && p.view.messages.length === 0
  // 펼치는 종이는 진짜 패널이 다 나타난 뒤에 치운다 — 같이 흐려지면 지도가 비쳐 보인다(12/02 실측)
  const [unfolding, setUnfolding] = useState(true)
  useEffect(() => {
    if (!opened || p.reduced) return
    const t = window.setTimeout(() => setUnfolding(false), (UNFOLD_TOTAL + 0.3) * 1000)
    return () => window.clearTimeout(t)
  }, [opened, p.reduced])

  return (
    <div className="landing">
      <ul className="trip-tags" aria-label="여행 조건">
        {tags.filter(Boolean).map((t, i) => (
          <li key={t} className="trip-tag" style={{ rotate: `${[-1.5, 1, -0.8][i] ?? 0}deg` }}>
            {t}
          </li>
        ))}
      </ul>

      {opened && !p.reduced && unfolding && <Unfold />}

      {opened && (
        <motion.aside
          ref={panel}
          className="advisor"
          aria-label="旅鳥 어드바이저"
          // 종이가 다 펼쳐지는 순간 내용이 나타난다
          initial={p.reduced ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.2, delay: UNFOLD_TOTAL }}
        >
          <h2 className="advisor-title">旅鳥 어드바이저</h2>
          <div className="advisor-body">
            {p.view.say && <p className="advisor-say">{p.view.say}</p>}
            <MapFocusContext.Provider value={setFocused}>
              <PlacementContext.Provider value={placement}>
                <Screen
                  messages={p.view.messages}
                  registry={registry}
                  catalogId={CATALOG_ID}
                  // 부품을 누른 뒤의 흐름(/chat/answer)은 다음 이슈
                  onAction={() => {}}
                />
              </PlacementContext.Provider>
            </MapFocusContext.Provider>
            {waiting && (
              <p className="advisor-wait" role="status">
                {p.trip.area}에 맞춰 화면을 짜는 중이에요…
              </p>
            )}
            {p.view.status === 'error' && (
              <div className="advisor-error" role="alert">
                <p>{p.view.error ?? '첫 화면을 불러오지 못했어요'}</p>
                <button type="button" className="btn" onClick={p.onRetry}>
                  다시 시도
                </button>
              </div>
            )}
          </div>
          <button type="button" className="btn ghost advisor-restart" onClick={restart}>
            처음부터
          </button>
        </motion.aside>
      )}

      <AnimatePresence>
        {opened && !p.reduced && birdTo && <BirdToCard key="hop" from={panel} target={birdTo} />}
      </AnimatePresence>
    </div>
  )
}
