// 구글 지도 로더 — 2D(maps2d) · 3D(maps3d)가 같이 쓰는 키 · 인증 · 로드 한도 · 카메라 모양
// 설계: notes/map.md
//
// 지도는 "로드 단위"로 과금된다. 한 번 띄운 지도에서 카메라를 움직이는 건 로드가 늘지 않는다.
// 콘솔의 하루 로드 할당량은 무제한이라 코드에서 막는다 (11/22 확인)
// 1) 지도는 페이지당 하나만 만들고 재사용한다 — 각 mount 함수의 shared. React StrictMode(개발)는
//    effect 를 두 번 돌려, 그냥 만들면 페이지를 열 때마다 로드가 2건이 된다
// 2) 브라우저마다 하루 로드 횟수를 세어 DAILY_LIMIT 를 넘으면 지도를 띄우지 않는다 (새로고침 반복 · 버그 대비)
import { setOptions } from '@googlemaps/js-api-loader'

export interface Camera {
  lat: number
  lng: number
  /** 바라보는 점에서 카메라까지 거리(m). 2D 는 같은 넓이가 보이는 줌으로 바꾼다 */
  range: number
  /** 0 = 바로 위, 90 = 수평 */
  tilt: number
  heading: number
}

export interface LatLng {
  lat: number
  lng: number
}

/** 지도 위 한 점에 붙은 자리. 화면은 el 안에 그리고, 지도는 카메라가 움직여도 el 을 그 점에 붙여 둔다 */
export interface MapPin {
  el: HTMLElement
  remove(): void
  /** 펼친 카드의 핀을 다른 핀 위로. 핀마다 따로 쌓여서 CSS z-index 로는 못 올린다 */
  front?(on: boolean): void
}

/** 지도를 가리는 화면 몫(px). 카메라를 맞출 때 이만큼 비켜 놓는다 */
export interface Inset {
  top: number
  right: number
  bottom: number
  left: number
}

/** 화면 코드가 지도에 내리는 명령. 2D · 3D 가 같은 모양이라 화면은 어느 지도인지 모른다 */
export interface MapView {
  flyTo(camera: Camera, durationMs: number): void
  jump(camera: Camera): void
  /** 시야각. 3D 는 급강하 때 넓혀 속도감을 준다. 2D 에는 시야각이 없어 아무 일도 하지 않는다 */
  setFov(fov: number): void
  readonly baseFov: number
  /** 점에 자리를 붙인다. 이 지도가 자리를 못 붙이면 null — 화면은 지도 밖(패널)에 그린다 */
  pin(at: LatLng): Promise<MapPin | null>
  /** 점들이 모두 보이게 카메라를 맞춘다. maxZoom 을 주면 그보다 가까이 들어가지 않는다 */
  fit(points: LatLng[], inset: Inset, maxZoom?: number): void
  /** 손으로 끌고 확대할 수 있게 한다. 연출 중에는 끈다 */
  setInteractive(on: boolean): void
  /** 카메라가 멈출 때마다(끌기 · 확대가 끝났을 때). 돌려받은 함수로 그만 듣는다 */
  onIdle(cb: () => void): () => void
  /** 카메라가 움직이는 동안 계속(끌기 · 확대 · 맞추기 애니메이션). 돌려받은 함수로 그만 듣는다 */
  onMove(cb: () => void): () => void
  /** 그 점이 지금 화면(브라우저 창 px)의 어디인가. 화면 밖이면 창 바깥 좌표.
   * 계산할 수 없는 지도(3D · 기울어진 2D)면 null */
  toScreen(at: LatLng): { x: number; y: number } | null
  /** 화면에서 떼어 낸다. 지도는 다음 mount 때 다시 쓴다 */
  detach(): void
}

export class DailyLimitError extends Error {}

/** 우리 스타일이 연결된 지도 ID. 없으면 구글 데모 ID(스타일 없음) — 2D 벡터 지도는 ID 가 꼭 있어야 한다 */
export const MAP_ID: string = import.meta.env.VITE_GOOGLE_MAPS_MAP_ID || 'DEMO_MAP_ID'

declare global {
  interface Window {
    gm_authFailure?: () => void
  }
}

// 키·리퍼러 인증 실패는 Promise 로 오지 않는다. 지도 생성은 성공으로 끝나고, 구글이 나중에
// 전역 gm_authFailure 를 부르며 지도 자리에 자기 오류 창을 띄운다 (11/22 RefererNotAllowedMapError 로 확인)
const authListeners = new Set<() => void>()
let authFailed = false

/** 인증 실패를 듣는다. 이미 실패했으면 바로 부른다. 돌려주는 함수로 그만 듣는다 */
export function onAuthFailure(listener: () => void): () => void {
  if (authFailed) listener()
  authListeners.add(listener)
  return () => {
    authListeners.delete(listener)
  }
}

const KEY = import.meta.env.VITE_GOOGLE_MAPS_BROWSER_KEY
export const DAILY_LIMIT = 100
const COUNTER_KEY = 'tabidori.mapLoads'

export function hasMapsKey(): boolean {
  return typeof KEY === 'string' && KEY.length > 0
}

/** 오늘 이 브라우저에서 센 지도 로드 수를 올린다. 한도를 넘으면 false */
export function countLoad(storage: Pick<Storage, 'getItem' | 'setItem'>, today: string): boolean {
  let n = 0
  try {
    const saved = JSON.parse(storage.getItem(COUNTER_KEY) ?? 'null') as {
      day: string
      n: number
    } | null
    if (saved?.day === today) n = saved.n
  } catch {
    // 저장소가 깨졌거나 막혀 있으면 0부터 센다
  }
  if (n >= DAILY_LIMIT) return false
  try {
    storage.setItem(COUNTER_KEY, JSON.stringify({ day: today, n: n + 1 }))
  } catch {
    // 저장이 안 되는 브라우저(사생활 보호 모드 등)는 세지 못해도 지도는 띄운다
  }
  return true
}

/** 로드 한도 확인 · 인증 실패 듣기 · 로더 설정. 지도를 새로 만들 때마다 부른다 */
export function prepareLoad(): void {
  if (!countLoad(window.localStorage, new Date().toISOString().slice(0, 10))) {
    throw new DailyLimitError(`지도 하루 ${DAILY_LIMIT}회 한도(이 브라우저)에 닿았어요`)
  }
  window.gm_authFailure = () => {
    authFailed = true
    authListeners.forEach((listener) => listener())
  }
  setOptions({ key: KEY, v: 'weekly', language: 'ko', region: 'JP' })
}
