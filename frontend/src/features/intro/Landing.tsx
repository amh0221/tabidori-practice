// 착지 직후 장면: 선회해 온 종이새가 펼쳐진 종이(BirdOverlay)와 바뀌어 대화 패널이 되고, Claude가 짠 첫 화면이 놓인다.
// 말 · 선택 칩은 패널에, 스팟 카드는 지도의 그 핀 옆 메모지로(펼친 카드는 한 번에 하나). 새는 첫 카드를 물어다 놓는다
import { animate, AnimatePresence, motion, useMotionValue, useTransform } from 'motion/react'
import {
  type ReactNode,
  type RefObject,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import { MapFocusContext } from '../../catalog/MapFocus/context'
import { type Placement, PlacementContext } from '../../catalog/placement'
import { registry } from '../../catalog/registry'
import { TrayContext } from '../../catalog/tray'
import { CATALOG_ID } from '../../catalog/types'
import type { Inset, MapView } from '../../map/loader'
import Screen from '../../renderer/Screen'
import { apply, empty } from '../../renderer/surfaceState'
import type { FirstView, Reply } from '../../stream/useChat'
import { formatKoreanDate } from '../../ui/date/dates'
import { answerText, hasAsk } from './answer'
import { MODE_LABEL, type Itinerary } from './oneLine'
import { PANEL_BOTTOM } from './panel'
import Tray from './Tray'
import './tray.css'
import type { Tray as TrayState } from './useTray'
import OffscreenTags from './OffscreenTags'
import { usePinLayout } from './usePinLayout'
import Stamp from './Stamp'
import { useSpotPins } from './useSpotPins'
import './landing.css'

// 지도를 가리는 몫 — 대화 패널(오른쪽) · 조건 칩(위). 핀 위에 얹히는 메모 카드(폭 200 · 높이 약 230)도
// 화면 안에 들어오게 위쪽은 카드 높이, 좌우는 카드 반 폭을 더 비운다. 패널 폭은 landing.css 의 .advisor 와 맞춘다
// 아래는 트레이(종이 벽) 위로 — 카드가 트레이에 가리지 않게
const INSET: Inset = { top: 300, right: 420 + 110, bottom: PANEL_BOTTOM + 24, left: 48 + 110 }

/** 종이새 모양(옆 실루엣). 부리는 오른쪽 위(62, 4). 접힌 선은 잉크 남색 — 시작 연출의 새와 같은 색 */
function PaperBird({ size }: { size: number }) {
  return (
    <svg width={size} height={size * 0.75} viewBox="0 0 64 48" aria-hidden="true">
      <path d="M2 30 L62 4 L36 44 L30 30 Z" className="paper-bird-body" />
      <path d="M30 30 L62 4" className="paper-bird-crease" />
    </svg>
  )
}

const BIRD = { w: 48, h: 36 }
/** 새 가운데에서 부리 끝까지(px) — 메모를 무는 자리 */
const BEAK = { x: (62 / 64) * BIRD.w - BIRD.w / 2, y: (4 / 48) * BIRD.h - BIRD.h / 2 }
/** 그림의 머리 방향(도). 부리가 오른쪽 위를 본다 */
const HEADING = (Math.atan2(BEAK.y, BEAK.x) * 180) / Math.PI

/** 카메라가 핀들을 다 맞춘 뒤(FIT_MS) 자리를 잰다 */
const FIT_MS = 700
const HOP = { fly: 1.4, drop: 0.45, leave: 0.8 }
type Pt = { x: number; y: number }

/**
 * 패널에서 접힌 메모를 부리에 물고 첫 카드 자리로 날아간다 → 핀 위에서 놓는다 → 메모가 떨어져 펼쳐지면(onDrop)
 * 카드가 나타난다 → 새는 화면 밖으로. 곡선을 따라 머리를 돌린다 — 방향이 고정이면 끌려가는 스티커처럼 보인다
 */
function BirdToCard(p: {
  from: RefObject<HTMLElement | null>
  target: HTMLElement
  onDrop: () => void
  /** 화면 밖으로 다 날아갔다 — 그 뒤로는 그리지 않는다 */
  onDone: () => void
}) {
  const [path, setPath] = useState<{ a: Pt; flip: number } | null>(null)
  // 메모를 놓는 순간의 부리 끝 · 떨어질 점. 그 순간 한 번 떠 둔다(그리는 중에 화면을 재지 않게)
  const [dropped, setDropped] = useState<{ from: Pt; to: Pt } | null>(null)
  const stage = dropped ? 'drop' : 'fly'
  // 메모를 꽂을 자리 = 그 장소의 파란 점. 카드는 아직 숨겨져 있어 보는 사람에게 보이는 표지는 점뿐이다 — 카드 테이프로 가면 카드 높이만큼 위(옆 핀 근처)에서 멈춰 "가다 말았다"로 보인다
  // 날아가는 동안 매번 다시 잰다 — 지도가 핀을 맞추며 아직 움직이는 중일 수 있다
  const dropNow = useCallback((): Pt => {
    const dot = (p.target.querySelector('.spot-pin-dot') ?? p.target).getBoundingClientRect()
    return { x: dot.left + dot.width / 2, y: dot.top + dot.height / 2 }
  }, [p.target])
  useEffect(() => {
    const t = window.setTimeout(() => {
      const from = p.from.current?.getBoundingClientRect()
      const a = from
        ? { x: from.left + 40, y: from.top + 72 }
        : { x: window.innerWidth - 200, y: 120 }
      setPath({ a, flip: dropNow().x < a.x ? -1 : 1 })
    }, FIT_MS)
    return () => window.clearTimeout(t)
  }, [p.from, dropNow])
  /** 지금 기준의 끝점(b)과 곡선 손잡이(c). 부리가 떨어뜨릴 자리 바로 위에 오게 — 왼쪽으로 날 때는 부리도 왼쪽 */
  const ends = useCallback((): { a: Pt; b: Pt; c: Pt; drop: Pt; flip: number } => {
    const { a, flip } = path ?? { a: { x: 0, y: 0 }, flip: 1 }
    const drop = dropNow()
    // 점 바로 위까지 내려와 메모를 놓는다
    const b = { x: drop.x - BEAK.x * flip, y: drop.y - 18 - BEAK.y }
    const c = { x: (a.x + b.x) / 2, y: Math.min(a.y, b.y) - 140 } // 위로 떴다가 내려간다
    return { a, b, c, drop, flip }
  }, [path, dropNow])

  // 진행은 하나: 0 → 1 은 날아가기, 1 → 2 는 메모를 놓고 날아 나가기. 위치 · 머리 방향 · 흐림을 이 값에서 함께 구한다
  const t = useMotionValue(0)
  useEffect(() => {
    if (!path) return
    const run = animate(t, 1, { duration: HOP.fly, ease: [0.45, 0, 0.35, 1] })
    void run.then(() => {
      const { b, drop, flip } = ends()
      setDropped({ from: { x: b.x + BEAK.x * flip, y: b.y + BEAK.y }, to: drop })
    })
    return () => run.stop()
  }, [path, t, ends])
  const { onDone } = p
  useEffect(() => {
    if (stage !== 'drop') return
    const run = animate(t, 2, { duration: HOP.leave, ease: 'easeIn' })
    void run.then(onDone)
    return () => run.stop()
  }, [stage, t, onDone])

  const at = (k: number): Pt => {
    if (!path) return { x: 0, y: 0 }
    const { a, c, b, flip } = ends()
    if (k > 1) return { x: b.x + flip * 220 * (k - 1), y: b.y - 260 * (k - 1) } // 앞쪽 위로 빠져나간다
    const m = 1 - k
    return {
      x: m * m * a.x + 2 * m * k * c.x + k * k * b.x,
      y: m * m * a.y + 2 * m * k * c.y + k * k * b.y,
    }
  }
  const x = useTransform(t, (k) => at(k).x - BIRD.w / 2)
  const y = useTransform(t, (k) => at(k).y - BIRD.h / 2)
  const opacity = useTransform(t, [0, 0.1, 1, 2], [0, 1, 1, 0])
  const rotate = useTransform(t, (k) => {
    if (!path) return 0
    const { a, c, b, flip } = ends()
    const LEAVE = (Math.atan2(-260, 220) * 180) / Math.PI - HEADING
    if (k > 1) return -10 + (LEAVE + 10) * Math.min((k - 1) * 3, 1)
    // 2차 베지어의 접선. 왼쪽으로 날 때는 그림을 뒤집으므로 x 를 같이 뒤집어 각도를 잰다
    const dx = 2 * (1 - k) * (c.x - a.x) + 2 * k * (b.x - c.x)
    const dy = 2 * (1 - k) * (c.y - a.y) + 2 * k * (b.y - c.y)
    // 가파르게 내려갈 때 머리가 땅을 향해 곤두박질치지 않게 기울기를 묶는다
    const deg = Math.min(Math.max((Math.atan2(dy, dx * flip) * 180) / Math.PI, -40), 40) - HEADING
    // 도착 직전에는 머리를 들어 멈춘다(메모를 놓는 자세)
    const stop = Math.max(0, k - 0.85) / 0.15
    return deg * (1 - stop) - 10 * stop
  })

  if (!path) return null
  return (
    <>
      <motion.div className="paper-bird" style={{ x, y, rotate, opacity, scaleX: path.flip }}>
        <PaperBird size={BIRD.w} />
        {stage === 'fly' && (
          <span
            className="paper-bird-memo"
            style={{ left: BIRD.w / 2 + BEAK.x - 5, top: BIRD.h / 2 + BEAK.y - 2 }}
          />
        )}
      </motion.div>
      {dropped && (
        <motion.span
          className="paper-bird-memo is-falling"
          // 부리 끝에서 점으로 돌며 떨어진다. 떨어지면 카드가 점에서 위로 자라난다
          initial={{ x: dropped.from.x - 5, y: dropped.from.y - 2, rotate: 0, scale: 1 }}
          animate={{
            x: dropped.to.x - 5,
            y: dropped.to.y,
            rotate: 200,
            scale: 1.6,
            opacity: [1, 1, 0],
          }}
          transition={{ duration: HOP.drop, ease: 'easeIn' }}
          onAnimationComplete={p.onDrop}
        />
      )}
    </>
  )
}

/**
 * 지나간 화면의 한마디(Note) 글. 타비도리는 말을 대부분 한마디 부품에 적는다 — 부품 자리가 새 화면으로 바뀌어도
 * 말은 대화에 남아야 한다(섞기: 말은 쌓이고 부품만 갈아 끼운다)
 */
function noteTexts(messages: unknown[]): string[] {
  const { surfaces } = apply(empty(), messages, CATALOG_ID)
  return [...surfaces.values()].flatMap((s) =>
    [...s.components.values()].flatMap((c) =>
      c.component === 'Note' && typeof c.text === 'string' ? [c.text] : [],
    ),
  )
}

/**
 * 기다리는 중 점 세 개. 꾸밈이라 화면 읽기에는 숨긴다 — 쓰는 중이라는 말은 입력란 아래 줄이 한다.
 * trailing: 말이 나온 뒤 말풍선 맨 아래에 홀로 — 부품이 다 올 때까지 아직 쓰는 중임을 보인다
 */
function WaitDots({ trailing = false }: { trailing?: boolean }) {
  return (
    <span className={`wait-dots${trailing ? ' is-trailing' : ''}`} aria-hidden="true">
      <i />
      <i />
      <i />
    </span>
  )
}

/** 대화 한 차례 — (답장이면) 내 말, 그리고 타비도리의 말풍선. 부품 · 기다림 · 오류는 children 으로 */
function BirdTurn(p: {
  turn: FirstView
  me: string | null
  /** 부품이 지금 이 말풍선에 있나. 아니면 그 화면의 한마디만 글로 남긴다 */
  current: boolean
  children: ReactNode
}) {
  const { current, turn } = p
  const said = useMemo(() => (current ? [] : noteTexts(turn.messages)), [current, turn.messages])
  return (
    <>
      {p.me !== null && (
        <li className="msg is-me">
          <span className="sr">나: </span>
          {p.me}
        </li>
      )}
      <li className="msg is-bird">
        <span className="msg-avatar" aria-hidden="true">
          <PaperBird size={22} />
        </span>
        <div className="msg-main">
          <span className="msg-who">타비도리</span>
          <div className="msg-bubble">
            {p.turn.say && <p className="advisor-say">{p.turn.say}</p>}
            {said.map((t, i) => (
              <p key={i} className="advisor-say">
                {t}
              </p>
            ))}
            {p.children}
          </div>
        </div>
      </li>
    </>
  )
}

/**
 * 답장 적기. 타비도리가 답하는 동안은 잠근다 — 같은 일정에 실행은 하나뿐이라 겹쳐 보내면 서버가 거절한다.
 * 잠글 때는 왜 잠겼는지 한 줄로 말한다: 이유 없이 막힌 단추는 고장처럼 보인다
 */
function Compose(p: {
  onSend: (text: string) => void
  busy: string | null
  /** 화면에 칩 · 날짜 질문이 있나. 있으면 「꼭 눌러야 하나?」 싶지 않게 적어도 된다고 알린다 */
  asking: boolean
}) {
  const { onSend, busy } = p
  const [draft, setDraft] = useState('')
  return (
    <form
      className="advisor-compose"
      onSubmit={(e) => {
        e.preventDefault()
        const text = draft.trim()
        if (!text || busy) return
        onSend(text)
        setDraft('')
      }}
    >
      <label className="sr" htmlFor="advisor-draft">
        타비도리에게 답장
      </label>
      <input
        id="advisor-draft"
        className="advisor-input"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        placeholder={p.asking ? '골라도 되고, 직접 적어도 돼요' : '답장 적기'}
        autoComplete="off"
        disabled={!!busy}
        aria-describedby={busy ? 'advisor-busy' : undefined}
      />
      <button type="submit" className="btn" disabled={!!busy}>
        보내기
      </button>
      {busy && (
        <p id="advisor-busy" className="advisor-busy">
          {busy}
        </p>
      )}
    </form>
  )
}

export default function Landing(p: {
  trip: Itinerary
  /** 처음 일정표에 붙인 우표 그림 — 같은 우표가 답장에도 붙어 있다 */
  stamp: number
  view: FirstView
  /** 착지 뒤 내 답장과 타비도리의 답 */
  replies: Reply[]
  onSend: (text: string) => void
  map: MapView | null
  reduced: boolean
  /** 종이새가 패널 크기로 다 펼쳐졌나 — 그 순간 패널로 바뀐다. 동작 줄이기면 처음부터 true */
  arrived: boolean
  onRetry: () => void
  onRestart: () => void
  tray: TrayState
}) {
  const opened = p.reduced || p.arrived
  // 펼친 카드 — 사용자가 고른 것(꼬리표 · 점) > 지도 초점 부품(MapFocus)이 가리킨 것 > 처음 꽂힌 핀
  const [picked, setPicked] = useState<string | null>(null)
  // 사용자가 카드를 접었나 — 그동안은 아무 카드도 펼치지 않는다(지도를 한눈에 보려고). 꼬리표 · 점을 누르면 다시 펼친다
  const [closed, setClosed] = useState(false)
  const openCard = useCallback((id: string) => {
    setClosed(false)
    setPicked(id)
  }, [])
  const closeCard = useCallback(() => setClosed(true), [])
  // 지도 초점 부품(MapFocus)이 가리킨 스팟
  const [focused, setFocused] = useState<string | null>(null)
  // 섞기(C): 말풍선은 쌓이고, 부품 자리는 하나 — 화면을 다시 짠 마지막 차례의 부품만 그린다.
  // 이전 카드가 위에 남으면 무엇이 바뀌었는지 덜 보이고 지도 카드와 어긋난다
  const turns: FirstView[] = [p.view, ...p.replies]
  const canvas = turns.reduce((at, t, i) => (t.messages.length ? i : at), 0)
  // 새 화면이면 펼친 카드 · 접음 · 지도 초점을 처음으로(그리는 중에 맞춘다 — 지난 그리기의 값을 기억하는 방식)
  const [shown, setShown] = useState(canvas)
  if (shown !== canvas) {
    setShown(canvas)
    setPicked(null)
    setClosed(false)
    setFocused(null)
  }
  // 지도 위 이전 카드는 useSpotPins 가 화면 번호(shown)가 바뀔 때 뗀다
  const {
    placement: pinPlacement,
    pins,
    spots,
    clear,
    focus,
  } = useSpotPins(p.map, INSET, opened, openCard, shown)
  const panel = useRef<HTMLElement>(null)

  const first = Object.keys(pins).find((k) => pins[k]) // 꽂힌 순서대로 쌓인다
  const openId = closed
    ? null
    : (picked ?? (focused && pins[focused] ? focused : null) ?? first ?? null)
  // 가까운 핀은 묶고, 펼친 카드는 다른 핀을 덜 가리는 쪽으로(usePinLayout)
  const { isOpen, tag } = usePinLayout(p.map, pins, openId, focus)
  const placement: Placement = useMemo(
    () => ({ ...pinPlacement, isOpen, tag, open: openCard, close: closeCard }),
    [pinPlacement, isOpen, tag, openCard, closeCard],
  )
  // 새는 처음 펼쳐진 카드에만 간다(사용자가 다른 카드를 열 때는 날지 않는다)
  const [birdTo, setBirdTo] = useState<HTMLElement | null>(null)
  const openEl = (openId && pins[openId]?.el) || null
  if (!birdTo && !picked && openEl) setBirdTo(openEl)
  // 새가 메모를 떨어뜨리기 전까지 그 카드는 숨겨 둔다
  const [delivered, setDelivered] = useState(p.reduced)
  const deliver = useCallback(() => setDelivered(true), [])
  // 새가 다 날아갔나. 끝난 새를 계속 그려 두면, 카드 자리가 사라졌을 때(답장이 화면을 다시 짬)
  // 사라진 자리를 다시 재다 화면 구석(0, 0)에 멈춘 채 남는다
  const [flown, setFlown] = useState(false)
  const flew = useCallback(() => setFlown(true), [])
  useLayoutEffect(() => {
    if (!birdTo || delivered) return
    birdTo.classList.add('is-pending')
    return () => {
      birdTo.classList.remove('is-pending')
      // 자라나는 연출은 한 번만 — 클래스가 남으면 그 카드를 닫았다 다시 열 때마다 또 자라난다
      birdTo.classList.add('is-delivered')
      birdTo.addEventListener('animationend', () => birdTo.classList.remove('is-delivered'), {
        once: true,
      })
    }
  }, [birdTo, delivered])
  // 연출이 끝나지 않아도(탭을 내려 둠 등) 카드는 나온다
  useEffect(() => {
    if (!birdTo || delivered) return
    const t = window.setTimeout(deliver, FIT_MS + (HOP.fly + HOP.drop) * 1000 + 1500)
    return () => window.clearTimeout(t)
  }, [birdTo, delivered, deliver])

  // 화면 밖 꼬리표를 누르면 — 한 곳이면 그리로 옮겨 카드를 펴고, 묶음이면 모두 보이게 맞춘다.
  // 누른 꼬리표는 사라지므로 포커스를 그 스팟으로 옮긴다(안 옮기면 다음 Tab 이 문서 맨 앞으로 튄다).
  // 카드는 다음 그리기에 생겨서 두 프레임 뒤에 찾는다
  const goTo = useCallback(
    (ids: string[]) => {
      const [lead] = ids
      if (!lead) return
      focus(ids)
      if (ids.length === 1) openCard(lead)
      const target = ids.length === 1 ? '.spot-pin-close' : '.spot-pin-label'
      requestAnimationFrame(() =>
        requestAnimationFrame(() => pins[lead]?.el.querySelector<HTMLElement>(target)?.focus()),
      )
    },
    [focus, openCard, pins],
  )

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

  // 트레이 접기 — 대화를 길게 읽거나 지도를 크게 볼 때. 담으면 다시 펼친다(날아갈 집게가 보여야 한다)
  const [trayFolded, setTrayFolded] = useState(false)
  const { has, add } = p.tray
  const trayActions = useMemo(
    () => ({
      has,
      add: (id: string, from: HTMLElement | null) => {
        setTrayFolded(false)
        void add(id, from)
      },
    }),
    [has, add],
  )

  const date = p.trip.date ? formatKoreanDate(p.trip.date) : '날짜 미정'
  const modes = p.trip.modes.map((m) => MODE_LABEL[m]).join(' · ')
  const tags = [p.trip.area ?? '', date, modes]
  // 대화의 첫 말 = 처음에 적은 한 줄. 칸에서만 골랐으면 고른 조건을 말처럼 잇는다
  const opening = p.trip.wish.trim() || [p.trip.area, modes].filter(Boolean).join(', ')
  const log = useRef<HTMLOListElement>(null)
  // 답장이 오가면 대화 맨 아래로. scrollIntoView 는 바깥 화면까지 굴려서 쓰지 않는다
  useEffect(() => {
    const el = log.current
    if (el) el.scrollTop = el.scrollHeight
  }, [p.replies])

  const busy = turns.some((t) => t.status === 'streaming')
    ? '타비도리가 답을 쓰는 중이에요'
    : p.view.status === 'error'
      ? '첫 화면이 열려야 답장할 수 있어요'
      : null

  return (
    <div className={`landing${trayFolded ? ' is-tray-folded' : ''}`}>
      <ul className="trip-tags" aria-label="여행 조건">
        {tags.filter(Boolean).map((t, i) => (
          <li key={t} className="trip-tag" style={{ rotate: `${[-1.5, 1, -0.8][i] ?? 0}deg` }}>
            {t}
          </li>
        ))}
      </ul>

      {opened && (
        <aside ref={panel} className="advisor" aria-label="타비도리 어드바이저">
          <header className="advisor-head">
            <h2 className="advisor-title">
              {/* 이름은 한글로 — 쓰는 사람이 한국인이라 한자 이름표는 읽는 법부터 찾게 만든다 */}
              타비도리 <span className="advisor-title-sub">어드바이저</span>
            </h2>
            {/* 자주 누르지 않는다 — 아래 버튼 줄을 대화 자리로 돌리려고 머리의 작은 글자로(12/08 현우) */}
            <button type="button" className="advisor-restart" onClick={restart}>
              처음부터
            </button>
            {/* 처음 일정표에 붙여 보낸 그 우표 · 소인 */}
            <Stamp area={p.trip.area} kind={p.stamp} affixed postmarked />
          </header>
          {/* 누가 말하는지: 내 말은 오른쪽 남색, 타비도리 는 왼쪽 종이 말풍선에 이름 */}
          <ol ref={log} className="advisor-log" aria-label="대화">
            {opening && (
              <li className="msg is-me">
                <span className="sr">나: </span>
                {opening}
              </li>
            )}
            {turns.map((t, i) => (
              <BirdTurn
                key={i}
                turn={t}
                me={i > 0 ? p.replies[i - 1]!.me : null}
                current={i === shown}
              >
                {i === shown && (
                  <MapFocusContext.Provider value={setFocused}>
                    <TrayContext.Provider value={trayActions}>
                      <PlacementContext.Provider value={placement}>
                        <Screen
                          // 차례가 바뀌면 화면째 새로 — 같은 부품 id 가 다른 스팟을 가리킬 수 있다
                          key={shown}
                          messages={t.messages}
                          registry={registry}
                          catalogId={CATALOG_ID}
                          // 칩 · 날짜를 누르면 그 값이 곧 내 답장. 담기는 카드가 트레이로 바로(TrayContext)
                          onAction={(e) => {
                            const text = answerText(e)
                            if (text && !busy) p.onSend(text)
                          }}
                        />
                      </PlacementContext.Provider>
                    </TrayContext.Provider>
                  </MapFocusContext.Provider>
                )}
                {t.status === 'streaming' && !t.say && t.messages.length === 0 && (
                  <p className="advisor-wait" role="status">
                    {i === 0
                      ? `${p.trip.area}에 맞춰 화면을 짜는 중이에요`
                      : '답장을 쓰는 중이에요'}
                    <WaitDots />
                  </p>
                )}
                {t.status === 'streaming' && (t.say || t.messages.length > 0) && (
                  <WaitDots trailing />
                )}
                {t.status === 'error' && (
                  <div className="advisor-error" role="alert">
                    <p>
                      {t.error ??
                        (i === 0 ? '첫 화면을 불러오지 못했어요' : '답장을 받지 못했어요')}
                    </p>
                    {i === 0 && (
                      <button type="button" className="btn" onClick={p.onRetry}>
                        다시 시도
                      </button>
                    )}
                  </div>
                )}
              </BirdTurn>
            ))}
          </ol>
          <Compose onSend={p.onSend} busy={busy} asking={hasAsk(turns[shown]?.messages ?? [])} />
        </aside>
      )}

      {opened && (
        <Tray
          tray={p.tray}
          reduced={p.reduced}
          area={p.trip.area}
          date={p.trip.date}
          folded={trayFolded}
          onFold={setTrayFolded}
        />
      )}

      <OffscreenTags
        map={p.map}
        spots={spots}
        pins={pins}
        open={openId}
        active={opened && (delivered || !birdTo)}
        onGo={goTo}
      />

      <AnimatePresence>
        {opened && !p.reduced && birdTo && !flown && (
          <BirdToCard key="hop" from={panel} target={birdTo} onDrop={deliver} onDone={flew} />
        )}
      </AnimatePresence>
    </div>
  )
}
