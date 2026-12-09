// 2D 벡터 지도(기울기 · 방향) + 우리 스타일 — 시작 연출의 지도. 화면 코드는 mountMap2D 가 돌려주는 명령만 부른다
// 설계: notes/map.md — 3D 건물 무늬가 종이새 · 핀과 겹쳐 2D 를 골랐다. 높이감은 새 그림자가 맡는다
// 과금: Dynamic Maps SKU(Essentials) — 지도 로드 1회 단위
import { importLibrary } from '@googlemaps/js-api-loader'
import { type Camera, type LatLng, type MapView, MAP_ID, prepareLoad } from './loader'

// 핀은 지도를 띄운 뒤 처음 붙일 때 불러온다(시작 연출에는 필요 없다)
const markerLib = () => importLibrary('marker')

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

/**
 * 점 → 지도 가운데에서 몇 px 떨어졌나(오른쪽 · 아래가 +). 위에서 똑바로 내려다볼 때(기울기 · 방향 0)의 웹 메르카토르.
 * 구글의 투영(OverlayView)을 쓰지 않는 까닭: 지도에 오버레이를 하나 더 얹어야 하고, 우리 화면은 핀을 읽을 때 늘 똑바로 내려다본다
 */
export function project(at: LatLng, center: LatLng, zoom: number): { dx: number; dy: number } {
  const scale = 256 * 2 ** zoom
  const x = (p: LatLng) => ((p.lng + 180) / 360) * scale
  const y = (p: LatLng) => {
    const s = Math.sin((p.lat * Math.PI) / 180)
    return (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * scale
  }
  // 날짜변경선을 넘는 경우는 짧은 쪽으로(일본 안에서는 일어나지 않지만 값이 튀지 않게)
  let dx = x(at) - x(center)
  if (dx > scale / 2) dx -= scale
  if (dx < -scale / 2) dx += scale
  return { dx, dy: y(at) - y(center) }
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
    async pin(at) {
      const { AdvancedMarkerElement } = await markerLib()
      const el = document.createElement('div')
      // 핀 자리는 우리 화면이 그린다. 구글 기본 핀은 쓰지 않는다
      const marker = new AdvancedMarkerElement({ map, position: at, content: el })
      return {
        el,
        remove: () => {
          marker.map = null
        },
        front: (on) => {
          marker.zIndex = on ? 1000 : null
        },
      }
    },
    setInteractive(on) {
      map.setOptions({ gestureHandling: on ? 'greedy' : 'none' })
    },
    onIdle(cb) {
      const l = map.addListener('idle', cb)
      return () => l.remove()
    },
    onMove(cb) {
      const l = map.addListener('bounds_changed', cb)
      return () => l.remove()
    },
    toScreen(at) {
      // 기울어지거나 돌아간 지도는 이 계산이 맞지 않는다 — 착지 뒤 핀을 읽을 때는 맞추기가 똑바로 세운다(fit)
      if (map.getTilt() || map.getHeading()) return null
      const c = map.getCenter()
      const zoom = map.getZoom()
      if (!c || zoom === undefined) return null
      const r = host.getBoundingClientRect()
      const { dx, dy } = project(at, { lat: c.lat(), lng: c.lng() }, zoom)
      return { x: r.left + r.width / 2 + dx, y: r.top + r.height / 2 + dy }
    },
    fit(points, inset, maxZoom) {
      if (points.length === 0) return
      stop()
      const lats = points.map((p) => p.lat)
      const lngs = points.map((p) => p.lng)
      const go = () => {
        // 한 점뿐이면 영역이 0 이라 최대 줌이 된다 — 줌은 두고 그 점으로만 옮긴다
        if (points.length === 1) return map.panTo(points[0]!)
        map.fitBounds(
          {
            north: Math.max(...lats),
            south: Math.min(...lats),
            east: Math.max(...lngs),
            west: Math.min(...lngs),
          },
          inset,
        )
        // fitBounds 에는 최대 줌이 없다 — 가까운 두 점이면 거리 한 블록이 화면을 채운다. 맞춘 뒤 줌을 되돌린다.
        // 이미 맞는 자리라 카메라가 안 움직이면 idle 이 오지 않는다 — 듣기를 남겨 두면 나중에 손으로 확대한 것까지 되돌려 버리므로 잠시 뒤 그만 듣는다
        if (maxZoom === undefined) return
        const cap = map.addListener('idle', () => {
          cap.remove()
          if ((map.getZoom() ?? 0) > maxZoom) map.setZoom(maxZoom)
        })
        window.setTimeout(() => cap.remove(), 2000)
      }
      // 기울어진 지도에서는 fitBounds 가 비켜 둘 몫(inset)을 제대로 못 맞춘다
      // 핀을 읽는 화면이라 위에서 똑바로 내려다본다. 같은 틀에 바로 맞추면 기울기가 덜 풀린 채 계산돼서, 기울기가 다 풀린 뒤(idle) 맞춘다
      if (map.getTilt() || map.getHeading()) {
        map.moveCamera({ tilt: 0, heading: 0 })
        const once = map.addListener('idle', () => {
          once.remove()
          go()
        })
        return
      }
      go()
    },
    detach() {
      stop()
      if (owner === me) {
        div?.remove()
        owner = null
      }
    },
  }
}
