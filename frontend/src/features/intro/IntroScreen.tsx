// 시작 연출: 종이 일정표 → 접기 → 1인칭으로 던지기 → 새 등 뒤 시점으로 비행 → 급강하 → 착지
// 설계: notes/map.md · notes/itinerary-sheet.md. 착지 뒤 장면은 Landing.tsx, 경로 투어는 다음 이슈
import { AnimatePresence, motion } from 'motion/react'
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  DailyLimitError,
  hasMapsKey,
  onAuthFailure,
  type Camera,
  type MapView,
} from '../../map/loader'
import { mountMap2D } from '../../map/maps2d'
import type { BirdMode } from './BirdOverlay'
import Hand from './Hand'
import PaperSheet from './PaperSheet'
import { landingFor } from './areas'
import { api, type Area } from '../../api/client'
import { useChat } from '../../stream/useChat'
import Landing from './Landing'
import { pickStamp } from './pickStamp'
import { useTray } from './useTray'
import { panelRect, TURN_S, UNFOLD_S } from './panel'
import {
  dropEditedNotes,
  EMPTY_ITINERARY,
  EXAMPLE_LINE,
  fromReading,
  hasAnyField,
  NEED_AREA,
  NO_AREA_LIST,
  planSeed,
  type FieldNotes,
  type Itinerary,
} from './oneLine'
import { FILL_MS, LAUNCH_TIMELINE, reached, reachedClasses, type Phase } from './timeline'
import './intro.css'

// three.js 는 크므로(약 0.5MB) 종이새가 필요해질 때 따로 불러온다
const BirdOverlay = lazy(() => import('./BirdOverlay'))

// 출발 카메라. 착지 카메라는 지역마다 — areas.ts
const JAPAN: Camera = { lat: 36.2, lng: 137.6, range: 2_400_000, tilt: 0, heading: 0 }

function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

function birdMode(phase: Phase): BirdMode {
  if (phase === 'fly') return 'fly'
  if (phase === 'dive') return 'dive'
  if (phase === 'land') return 'land'
  // 착지에서 멈추지 않고 오른쪽으로 선회해 대화 패널 자리로 — 거기서 종이가 펼쳐진다(Landing)
  if (phase === 'done') return 'exit'
  return 'hidden'
}

export default function IntroScreen() {
  const [phase, setPhase] = useState<Phase>('write')
  const [line, setLine] = useState('')
  const [trip, setTrip] = useState<Itinerary>(EMPTY_ITINERARY)
  const [notes, setNotes] = useState<FieldNotes>({})
  // 받아 적기 상태. error 면 "칸에서 직접 골라 주세요"
  const [reading, setReading] = useState<'idle' | 'busy' | 'error'>('idle')
  // 착지 뒤 대화. [접어서 날리기] 때 첫 화면을 받기 시작해 연출(약 4초) 동안 부품을 모아 둔다
  const chat = useChat()
  // 담은 곳 — 일정이 생기면 그 일정의 트레이
  const tray = useTray(chat.planId)
  // 종이새가 패널 크기로 다 펼쳐졌나 — 그 순간 진짜 패널(Landing)로 바꾼다
  const [arrived, setArrived] = useState(false)
  // 이번 편지의 우표 그림. 일정표와 도착한 답장에 같은 우표가 붙는다. 처음부터 다시 쓰면 새로 뽑는다
  const [stamp, setStamp] = useState(pickStamp)
  const [panel, setPanel] = useState(panelRect)
  const onExited = useCallback(() => setArrived(true), [])
  // 새가 못 오는 경우(three.js 를 아직 못 불러옴 · 그리기 실패)에도 패널은 열린다. 선회 + 펼침보다 넉넉히
  useEffect(() => {
    if (phase !== 'done') return
    const t = window.setTimeout(() => setArrived(true), (TURN_S + UNFOLD_S + 0.5) * 1000)
    return () => window.clearTimeout(t)
  }, [phase])
  const alive = useRef(true)
  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])
  const [mapState, setMapState] = useState<'nokey' | 'loading' | 'ready' | 'error' | 'limit'>(
    hasMapsKey() ? 'loading' : 'nokey',
  )
  const mapHost = useRef<HTMLDivElement>(null)
  const map = useRef<MapView | null>(null)
  // 착지 화면(핀 · 카드)에 넘기는 쪽. 렌더 중에는 ref 를 읽지 않는다
  const [mapView, setMapView] = useState<MapView | null>(null)
  const timers = useRef<number[]>([])
  const phaseRef = useRef<Phase>(phase)
  useEffect(() => {
    phaseRef.current = phase
  }, [phase])
  // 지역 목록(GET /api/areas). 불러오는 중이면 null, 실패하면 빈 목록
  const [areas, setAreas] = useState<Area[] | null>(null)
  useEffect(() => {
    let on = true
    api
      .areas()
      .then((list) => on && setAreas(list))
      .catch(() => {
        if (!on) return
        setAreas([])
        setNotes((n) => ({ ...n, area: '지역 목록을 불러오지 못했어요. 한 줄로 적어 주세요' }))
      })
    return () => {
      on = false
    }
  }, [])
  // 지도 콜백 · 타이머가 읽는다. 카메라 effect 보다 먼저 선언해야 같은 렌더의 값을 본다
  const landing = useMemo(() => landingFor(areas ?? [], trip.area), [areas, trip.area])
  const landingRef = useRef(landing)
  useEffect(() => {
    landingRef.current = landing
  }, [landing])

  // 지도는 페이지당 한 번만 만든다 (로드 1회 = 과금 1건). 다시 붙을 땐 같은 지도를 재사용 — map/loader.ts
  useEffect(() => {
    if (!hasMapsKey() || !mapHost.current) return
    let alive = true
    const stopListening = onAuthFailure(() => alive && setMapState('error'))
    mountMap2D(mapHost.current, JAPAN)
      .then((m) => {
        if (!alive) return m.detach()
        map.current = m
        setMapView(m)
        // 지도가 늦게 떠서 연출이 이미 지나갔으면 도착 위치로 맞춘다
        if (reached(phaseRef.current, 'fly') && landingRef.current) m.jump(landingRef.current.low)
        // 인증 실패가 먼저 왔으면 그대로 둔다
        setMapState((s) => (s === 'error' ? s : 'ready'))
      })
      .catch((e: unknown) => alive && setMapState(e instanceof DailyLimitError ? 'limit' : 'error'))
    return () => {
      alive = false
      stopListening()
      map.current?.detach()
      map.current = null
      setMapView(null)
    }
  }, [])

  const clearTimers = () => {
    timers.current.forEach((t) => window.clearTimeout(t))
    timers.current = []
  }
  useEffect(() => clearTimers, [])

  // 단계가 바뀔 때 지도 카메라를 움직인다
  useEffect(() => {
    const m = map.current
    const to = landingRef.current
    if (!m || !to) return
    if (phase === 'fly') m.flyTo(to.high, 1200)
    if (phase === 'dive') {
      m.flyTo(to.low, 700)
      m.setFov(m.baseFov + 20) // 급강하 속도감. 3D 지도에서만 효과가 있다(2D 는 시야각이 없다)
    }
    if (phase === 'land') m.setFov(m.baseFov)
  }, [phase])

  const finish = useCallback(() => {
    clearTimers()
    map.current?.setFov(map.current.baseFov)
    if (landingRef.current) map.current?.jump(landingRef.current.low)
    setPhase('done')
  }, [])

  /** 한 줄을 Claude에게 보내 칸을 채운다. 비어 있으면 예시 문장으로. 실패하면 null */
  const fill = async (): Promise<{ trip: Itinerary; notes: FieldNotes } | null> => {
    if (reading === 'busy') return null
    const text = line.trim() || EXAMPLE_LINE
    if (!line.trim()) setLine(EXAMPLE_LINE)
    setReading('busy')
    try {
      const res = fromReading(await api.readLine(text))
      if (!alive.current) return null
      setTrip(res.trip)
      setNotes(res.notes)
      setReading('idle')
      setPhase('filled')
      return res
    } catch {
      if (alive.current) setReading('error')
      return null
    }
  }

  /** 일정을 만들고 첫 화면을 받기 시작한다. again 이면 방금 일정으로 다시 받는다(useChat) */
  const begin = (t: Itinerary, again = false) => {
    const seed = planSeed(t, areas ?? [])
    // needArea 를 지났으면 있다. 못 찾는 경우는 needArea 가 막는다
    if (seed) void chat.start(seed, t.wish.trim() || null, again)
  }

  const startTimeline = (delay: number) => {
    setArrived(false)
    setPanel(panelRect())
    if (prefersReducedMotion()) return finish()
    for (const [p, at] of LAUNCH_TIMELINE) {
      timers.current.push(window.setTimeout(() => setPhase(p), delay + at))
    }
  }

  // 지역 칩으로 초점을 옮겨, 스크린리더가 질문과 이유(legend)를 읽게 한다.
  // 받아 적는 중에는 칩이 잠겨 있어 바로 옮기면 안 먹는다 — 다시 그린 뒤에 옮긴다
  const [focusArea, setFocusArea] = useState(0)
  useEffect(() => {
    if (focusArea) document.querySelector<HTMLInputElement>('input[name="area"]')?.focus()
  }, [focusArea])

  /** 지역이 없으면 날리지 않는다 — 새가 내려앉을 곳이 필요하다. 날짜는 없어도 된다(필요한 곳은 [검증하기]뿐) */
  const needArea = (t: Itinerary): boolean => {
    if (t.area && planSeed(t, areas ?? [])) return false
    const why = t.area ? NO_AREA_LIST : NEED_AREA
    setNotes((n) => ({ ...n, area: n.area ?? why }))
    setFocusArea((k) => k + 1)
    return true
  }

  const launch = async () => {
    if (reached(phase, 'stamp') || reading === 'busy') return
    clearTimers()
    // 한 줄만 쓰고 바로 Enter: 먼저 받아 적고, 손글씨가 다 적힌 뒤(FILL_MS) 접는다.
    // 칸에서 직접 고른 게 있으면 그대로 날린다 — 예시로 덮어쓰지 않는다
    if (phase === 'write' && !hasAnyField(trip)) {
      const got = await fill()
      if (!got || !alive.current) return
      // 비운 칸이 있으면 이유를 읽고 고칠 수 있게 멈춘다. 다시 [접어서 날리기]로 출발
      if (Object.keys(got.notes).length > 0 || needArea(got.trip)) return
      begin(got.trip)
      return startTimeline(prefersReducedMotion() ? 0 : FILL_MS)
    }
    if (needArea(trip)) return
    begin(trip)
    startTimeline(0)
  }

  const restart = () => {
    clearTimers()
    setStamp(pickStamp())
    chat.stop()
    map.current?.jump(JAPAN)
    setReading('idle')
    setPhase('write')
  }

  const playing = reached(phase, 'stamp') && phase !== 'done'

  return (
    <div className={`intro ${reachedClasses(phase)}`}>
      {/* 실패하면 구글 오류 창째 숨기고 우리 안내만 남긴다. 안 숨기면 종이새가 오류 창을 가린다 */}
      <div className="map-host" ref={mapHost} hidden={mapState === 'error'} />
      <div className="dim" />
      <div className="wind" aria-hidden="true">
        {Array.from({ length: 14 }, (_, i) => (
          <span
            key={i}
            style={{
              ['--a' as string]: `${(360 / 14) * i}deg`,
              ['--d' as string]: `${(i % 5) * 0.07}s`,
            }}
          />
        ))}
      </div>
      <div className="ripple" aria-hidden="true" />

      <PaperSheet
        line={line}
        onLineChange={setLine}
        value={trip}
        areas={areas}
        onChange={(next) => {
          setNotes((n) => dropEditedNotes(n, trip, next))
          setTrip(next)
        }}
        notes={notes}
        filled={reached(phase, 'filled')}
        stamped={reached(phase, 'stamp')}
        stamp={stamp}
        reading={reading}
        onFill={() => void fill()}
        onLaunch={() => void launch()}
        locked={playing || phase === 'done'}
      />
      <Hand />
      {reached(phase, 'fold') && !(phase === 'done' && arrived) && (
        <Suspense fallback={null}>
          <BirdOverlay
            mode={birdMode(phase)}
            still={prefersReducedMotion()}
            panel={panel}
            onExited={onExited}
          />
        </Suspense>
      )}

      <AnimatePresence>
        {playing && (
          <motion.button
            key="skip"
            type="button"
            className="btn skip"
            onClick={finish}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            건너뛰기
          </motion.button>
        )}
      </AnimatePresence>
      {phase === 'done' && (
        <Landing
          trip={trip}
          stamp={stamp}
          view={chat.view}
          replies={chat.replies}
          onSend={chat.send}
          map={mapState === 'ready' ? mapView : null}
          reduced={prefersReducedMotion()}
          arrived={arrived}
          onRetry={() => begin(trip, true)}
          onRestart={restart}
          tray={tray}
        />
      )}
      {/* 맨 뒤에 둬서 종이새 캔버스보다 위에 그린다 */}
      {mapState !== 'ready' && (
        <div className="map-fallback">
          {mapState === 'nokey' && (
            <p>구글 지도 키가 없어 지도 없이 재생해요 (.env 의 VITE_GOOGLE_MAPS_BROWSER_KEY)</p>
          )}
          {mapState === 'error' && (
            <p>
              지도를 불러오지 못해 지도 없이 재생해요. 브라우저 콘솔의 Google Maps 오류를 확인하세요
            </p>
          )}
          {mapState === 'limit' && (
            <p>오늘 지도 로드 한도에 닿아 지도 없이 재생해요 (map/loader.ts DAILY_LIMIT)</p>
          )}
        </div>
      )}
    </div>
  )
}
