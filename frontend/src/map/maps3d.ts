// 구글 3D 지도는 이 파일을 거쳐서만 쓴다. 화면 코드는 mountMap3D 가 돌려주는 명령만 부른다 (frontend 규칙)
// 설계: notes/map.md
// 과금: Immersive Maps SKU — 지도 로드 1회 단위. 한 번 띄운 지도에서 카메라를 움직이는 건 로드가 늘지 않는다
//
// 로드를 늘리지 않기 위한 장치 두 가지 (콘솔의 "3D Map loads per day"는 무제한·조정 불가라 코드에서 막는다, 11/22 확인)
// 1) 지도 요소는 페이지당 하나만 만들고 재사용한다. React StrictMode(개발)는 effect 를 두 번 돌려
//    그냥 만들면 페이지를 열 때마다 로드가 2건이 된다 → 화면이 다시 붙어도 같은 요소를 옮겨 붙인다
// 2) 브라우저마다 하루 로드 횟수를 세어 DAILY_LIMIT 를 넘으면 지도를 띄우지 않는다 (새로고침 반복·버그 대비)
import { importLibrary, setOptions } from '@googlemaps/js-api-loader'

export interface Camera {
  lat: number
  lng: number
  /** 바라보는 점에서 카메라까지 거리(m) */
  range: number
  /** 0 = 바로 위, 90 = 수평 */
  tilt: number
  heading: number
}

export interface Map3D {
  flyTo(camera: Camera, durationMs: number): void
  jump(camera: Camera): void
  /** 시야각. 급강하 때 넓혀 속도감을 준다 */
  setFov(fov: number): void
  readonly baseFov: number
  /** 화면에서 떼어 낸다. 요소는 다음 mount 때 다시 쓴다 */
  detach(): void
}

export class DailyLimitError extends Error {}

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
const COUNTER_KEY = 'tabidori.map3dLoads'

export function hasMapsKey(): boolean {
  return typeof KEY === 'string' && KEY.length > 0
}

/** 오늘 이 브라우저에서 센 3D 지도 로드 수를 올린다. 한도를 넘으면 false */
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

function toOptions(c: Camera) {
  return {
    center: { lat: c.lat, lng: c.lng, altitude: 0 },
    range: c.range,
    tilt: c.tilt,
    heading: c.heading,
  }
}

let shared: Promise<google.maps.maps3d.Map3DElement> | null = null
/** 지금 요소를 붙여 둔 쪽. 먼저 떠난 쪽의 detach 가 나중에 붙은 쪽의 지도를 떼지 않게 한다 */
let owner: object | null = null

async function createElement(start: Camera): Promise<google.maps.maps3d.Map3DElement> {
  if (!countLoad(window.localStorage, new Date().toISOString().slice(0, 10))) {
    throw new DailyLimitError(`3D 지도 하루 ${DAILY_LIMIT}회 한도(이 브라우저)에 닿았어요`)
  }
  window.gm_authFailure = () => {
    authFailed = true
    authListeners.forEach((listener) => listener())
  }
  setOptions({ key: KEY, v: 'weekly', language: 'ko', region: 'JP' })
  const { Map3DElement } = await importLibrary('maps3d')
  const el = new Map3DElement({
    ...toOptions(start),
    mode: 'HYBRID',
    defaultUIHidden: true,
    description: '여행지를 보여 주는 3D 지도',
  })
  el.style.position = 'absolute'
  el.style.inset = '0'
  return el
}

export async function mountMap3D(host: HTMLElement, start: Camera): Promise<Map3D> {
  shared ??= createElement(start).catch((e: unknown) => {
    shared = null
    throw e
  })
  const el = await shared
  const me = {}
  owner = me
  host.append(el)
  const baseFov = el.fov ?? 45

  return {
    baseFov,
    flyTo(camera, durationMs) {
      el.flyCameraTo({ endCamera: toOptions(camera), durationMillis: durationMs })
    },
    jump(camera) {
      el.stopCameraAnimation()
      el.flyCameraTo({ endCamera: toOptions(camera), durationMillis: 0 })
    },
    setFov(fov) {
      el.fov = fov
    },
    detach() {
      // StrictMode 에서는 "먼저 만든 쪽"의 detach 가 "나중에 붙은 쪽" 뒤에 불린다 (IntroScreen.test 재현)
      if (owner === me) {
        el.remove()
        owner = null
      }
    },
  }
}
