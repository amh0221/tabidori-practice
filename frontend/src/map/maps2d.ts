// 2D 벡터 지도(기울기 · 방향) + 우리 스타일 — 시작 연출의 지도. 화면 코드는 mountMap2D 가 돌려주는 명령만 부른다
// 설계: notes/map.md — 3D 건물 무늬가 종이새 · 핀과 겹쳐 2D 를 골랐다. 높이감은 새 그림자가 맡는다
// 과금: Dynamic Maps SKU(Essentials) — 지도 로드 1회 단위
import { importLibrary } from '@googlemaps/js-api-loader'
import { type Camera, type MapView, MAP_ID, prepareLoad } from './loader'

const FOV = 45 // 3D 지도의 기본 시야각 — 같은 range 가 같은 넓이로 보이게 맞춘다
const METERS_PER_PX_Z0 = 156543.03392 // 웹 메르카토르 적도 기준, 줌 0 에서 1px

/**
 * 3D 카메라의 거리(range, m) → 2D 줌. 화면 높이에 보이는 땅의 길이가 같아지도록 맞춘다.
 * 3D 는 "얼마나 떨어져서 보나", 2D 는 "1px 이 몇 m 인가"로 넓이를 정한다
 */
export function rangeToZoom(range: number, lat: number, heightPx: number): number {
  const ground = 2 * range * Math.tan(((FOV / 2) * Math.PI) / 180)
  const metersPerPx = ground / Math.max(heightPx, 1)
  const zoom = Math.log2((METERS_PER_PX_Z0 * Math.cos((lat * Math.PI) / 180)) / metersPerPx)
  return Math.min(22, Math.max(0, zoom))
}

/** 각도는 짧은 쪽으로 돈다(350° → 10° 는 +20°) */
function lerpAngle(a: number, b: number, t: number): number {
  const d = ((((b - a) % 360) + 540) % 360) - 180
  return a + d * t
}

const easeInOut = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2)

let shared: Promise<google.maps.Map> | null = null
let owner: object | null = null
let div: HTMLDivElement | null = null

async function create(start: Camera): Promise<google.maps.Map> {
  prepareLoad()
  const { Map, RenderingType } = await importLibrary('maps')
  div = document.createElement('div')
  div.style.position = 'absolute'
  div.style.inset = '0'
  const map = new Map(div, {
    mapId: MAP_ID,
    renderingType: RenderingType.VECTOR,
    center: { lat: start.lat, lng: start.lng },
    zoom: rangeToZoom(start.range, start.lat, window.innerHeight),
    tilt: start.tilt,
    heading: start.heading,
    disableDefaultUI: true,
    gestureHandling: 'none', // 연출 중에는 손으로 움직이지 않는다
    keyboardShortcuts: false,
  })
  return map
}

export async function mountMap2D(host: HTMLElement, start: Camera): Promise<MapView> {
  shared ??= create(start).catch((e: unknown) => {
    shared = null
    throw e
  })
  const map = await shared
  const me = {}
  owner = me
  host.append(div!)
  let raf = 0

  const camera = (c: Camera) => ({
    center: { lat: c.lat, lng: c.lng },
    zoom: rangeToZoom(c.range, c.lat, host.clientHeight || window.innerHeight),
    tilt: c.tilt,
    heading: c.heading,
  })

  const stop = () => cancelAnimationFrame(raf)

  return {
    baseFov: FOV,
    flyTo(target, durationMs) {
      stop()
      const from = {
        lat: map.getCenter()?.lat() ?? target.lat,
        lng: map.getCenter()?.lng() ?? target.lng,
        zoom: map.getZoom() ?? 5,
        tilt: map.getTilt() ?? 0,
        heading: map.getHeading() ?? 0,
      }
      const to = camera(target)
      const t0 = performance.now()
      const step = (now: number) => {
        const t = Math.min(1, (now - t0) / Math.max(durationMs, 1))
        const k = easeInOut(t)
        map.moveCamera({
          center: {
            lat: from.lat + (to.center.lat - from.lat) * k,
            lng: from.lng + (to.center.lng - from.lng) * k,
          },
          zoom: from.zoom + (to.zoom - from.zoom) * k,
          tilt: from.tilt + (to.tilt - from.tilt) * k,
          heading: lerpAngle(from.heading, to.heading, k),
        })
        if (t < 1) raf = requestAnimationFrame(step)
      }
      raf = requestAnimationFrame(step)
    },
    jump(target) {
      stop()
      map.moveCamera(camera(target))
    },
    // 2D 지도에는 시야각이 없다 — 급강하 속도감은 3D 에서만
    setFov() {},
    detach() {
      stop()
      if (owner === me) {
        div?.remove()
        owner = null
      }
    },
  }
}
