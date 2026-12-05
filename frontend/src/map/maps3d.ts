// 실사 3D 지도(Map3DElement, 위성 사진 위). 화면 코드는 mountMap3D 가 돌려주는 명령만 부른다
// 설계: notes/map.md — 시작 연출은 2D(maps2d)로 옮겼고, 이 파일은 부품 "실제 모습 보기"에 쓴다
import { importLibrary } from '@googlemaps/js-api-loader'
import { type Camera, type MapView, prepareLoad } from './loader'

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
  prepareLoad()
  const { Map3DElement } = await importLibrary('maps3d')
  const el = new Map3DElement({
    ...toOptions(start),
    mode: 'HYBRID',
    // 기본값 FOLLOW_SYSTEM 은 OS 가 다크 모드면 지도 글자 · 길도 다크로 그린다
    colorScheme: 'LIGHT',
    defaultUIHidden: true,
    description: '여행지를 보여 주는 3D 지도',
  })
  el.style.position = 'absolute'
  el.style.inset = '0'
  return el
}

export async function mountMap3D(host: HTMLElement, start: Camera): Promise<MapView> {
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
    // 실사 3D 는 "실제 모습 보기" 부품용이라 핀 · 카드를 얹지 않는다
    pin: async () => null,
    fit() {},
    setInteractive() {},
    onIdle: () => () => {},
    onMove: () => () => {},
    toScreen: () => null,
    detach() {
      // StrictMode 에서는 "먼저 만든 쪽"의 detach 가 "나중에 붙은 쪽" 뒤에 불린다
      if (owner === me) {
        el.remove()
        owner = null
      }
    },
  }
}
