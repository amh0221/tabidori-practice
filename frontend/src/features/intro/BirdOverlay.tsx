// 종이새 — 지도 위에 겹친 투명 three.js 화면. 카메라가 새 바로 뒤를 따라가므로
// 새는 화면 아래쪽에 거의 고정되고, 움직임은 지도가 맡는다 → 두 화면의 좌표를 맞출 필요가 없다
import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js'
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js'
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js'

/** exit: 착지에서 멈추지 않고 오른쪽으로 선회해 대화 패널 자리로 가며 날개를 접는다(Landing 이 그 자리에서 종이를 편다) */
export type BirdMode = 'hidden' | 'fly' | 'dive' | 'land' | 'exit'

interface Props {
  mode: BirdMode
  /** 동작 줄이기 설정이면 움직이지 않고 끝 자세만 그린다 */
  still?: boolean
  /** exit 의 도착점(화면 px) — 대화 패널 가운데 */
  exitTo?: { x: number; y: number }
  /** exit 가 끝나 새가 사라졌을 때 한 번 */
  onExited?: () => void
}

/**
 * 착지 → 선회 → 패널 자리까지를 한 곡선으로(land 가 시작된 때부터 잰다). 착지에서 멈추지 않는다 —
 * 급강하 끝의 속도를 그대로 이어받아 앞으로 내려앉듯 미끄러지다 오른쪽으로 크게 돌아 나간다
 */
const TURN_S = 1.45

const PAPER = 0xf6f1e6
const PAPER_SHADE = 0xe6dcc6
const INK = 0x233d6b

function tri(a: number[], b: number[], c: number[]): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute([...a, ...b, ...c], 3))
  g.computeVertexNormals()
  return g
}

// 접힌 선. WebGL 의 기본 선(LineBasicMaterial)은 굵기가 늘 1px 이라 베이지 지도 위에서 흐려진다.
// LineSegments2 는 선을 삼각형으로 그려 픽셀 굵기를 지킨다 — 대신 화면 크기(resolution)를 알려 줘야 한다
const FOLD_WIDTH_PX = 1.8

function paperMesh(geo: THREE.BufferGeometry, color: number, fold: LineMaterial): THREE.Group {
  const group = new THREE.Group()
  const mat = new THREE.MeshLambertMaterial({ color, side: THREE.DoubleSide, flatShading: true })
  group.add(new THREE.Mesh(geo, mat))
  const edges = new THREE.EdgesGeometry(geo)
  const lines = new LineSegmentsGeometry().fromEdgesGeometry(edges)
  edges.dispose()
  group.add(new LineSegments2(lines, fold))
  return group
}

/** 뒤에서 본 종이새. -z 쪽(화면 안쪽)을 향해 난다 */
function buildBird(fold: LineMaterial) {
  const bird = new THREE.Group()
  const piece = (geo: THREE.BufferGeometry, color: number) => paperMesh(geo, color, fold)
  // 몸통: 마름모 두 장(위아래)으로 접힌 종이 느낌
  bird.add(piece(tri([0, 0.12, 0.9], [0, 0, -0.9], [0.16, 0, 0]), PAPER))
  bird.add(piece(tri([0, 0.12, 0.9], [0, 0, -0.9], [-0.16, 0, 0]), PAPER_SHADE))
  // 꼬리
  bird.add(piece(tri([0, 0.05, 0.6], [0.12, 0.25, 1.15], [-0.12, 0.25, 1.15]), PAPER_SHADE))
  // 날개: 어깨(원점)에 축을 둔 그룹을 돌려 날갯짓
  const left = new THREE.Group()
  left.add(piece(tri([0, 0, -0.35], [0, 0, 0.35], [-1.6, 0.15, 0.25]), PAPER))
  left.position.set(-0.08, 0.05, 0)
  const right = new THREE.Group()
  right.add(piece(tri([0, 0, -0.35], [0, 0, 0.35], [1.6, 0.15, 0.25]), PAPER_SHADE))
  right.position.set(0.08, 0.05, 0)
  bird.add(left, right)
  return { bird, left, right }
}

/**
 * 땅에 떨어진 그림자. 2D 지도에서 높이를 읽게 하는 단서다 —
 * 높이 날 때는 크고 옅게 비켜 떨어지고, 내려앉을수록 새 밑으로 모이며 진해진다
 */
function buildShadow(): THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial> {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const ctx = c.getContext('2d')
  if (ctx) {
    const g = ctx.createRadialGradient(64, 64, 0, 64, 64, 64)
    g.addColorStop(0, 'rgba(255,255,255,1)')
    g.addColorStop(0.5, 'rgba(255,255,255,0.55)')
    g.addColorStop(1, 'rgba(255,255,255,0)')
    ctx.fillStyle = g
    ctx.fillRect(0, 0, 128, 128)
  }
  const tex = new THREE.CanvasTexture(c)
  const mat = new THREE.MeshBasicMaterial({
    map: tex,
    color: INK, // 검정 대신 잉크색 — 종이 + 잉크 두 색 안에서 끝낸다
    transparent: true,
    depthWrite: false,
  })
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 1.5), mat)
  mesh.rotation.x = -Math.PI / 2 // 바닥에 눕힌다 — 카메라가 비스듬해 저절로 납작해 보인다
  mesh.renderOrder = -1
  return mesh
}

function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas')
    return Boolean(c.getContext('webgl2') ?? c.getContext('webgl'))
  } catch {
    return false
  }
}

export default function BirdOverlay({ mode, still = false, exitTo, onExited }: Props) {
  const hostRef = useRef<HTMLDivElement>(null)
  const modeRef = useRef<BirdMode>(mode)
  const changedAt = useRef(0)
  // 착지 곡선이 시작된 때. land → exit 로 바뀌어도 이어서 잰다(바뀌는 순간 멈칫하지 않게)
  const turnAt = useRef(0)
  const stillRef = useRef(still)
  useEffect(() => {
    stillRef.current = still
  }, [still])
  const exitRef = useRef({ to: exitTo, done: onExited })
  useEffect(() => {
    exitRef.current = { to: exitTo, done: onExited }
  }, [exitTo, onExited])
  // WebGL 이 없으면 새를 그리지 못한다 — 선회를 기다리지 않고 바로 다음 장면(종이 펴기)으로 넘긴다
  useEffect(() => {
    if (mode === 'exit' && !webglAvailable()) onExited?.()
  }, [mode, onExited])

  useEffect(() => {
    modeRef.current = mode
    changedAt.current = performance.now()
    if (mode === 'land' || (mode === 'exit' && !turnAt.current)) turnAt.current = changedAt.current
    if (mode === 'fly' || mode === 'hidden') turnAt.current = 0
  }, [mode])

  useEffect(() => {
    const host = hostRef.current
    if (!host || !webglAvailable()) return

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    host.append(renderer.domElement)

    const scene = new THREE.Scene()
    scene.add(new THREE.AmbientLight(0xffffff, 1.4))
    const sun = new THREE.DirectionalLight(0xffffff, 1.6)
    sun.position.set(2, 5, 3)
    scene.add(sun)

    const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100)
    camera.position.set(0, 1.1, 4.2)
    camera.lookAt(0, 0, -3)

    const fold = new LineMaterial({ color: INK, linewidth: FOLD_WIDTH_PX })
    const { bird, left, right } = buildBird(fold)
    bird.visible = false
    scene.add(bird)
    const shadow = buildShadow()
    shadow.visible = false
    scene.add(shadow)

    const resize = () => {
      const { clientWidth: w, clientHeight: h } = host
      renderer.setSize(w, h, false)
      camera.aspect = w / Math.max(h, 1)
      camera.updateProjectionMatrix()
      fold.resolution.set(w, h)
    }
    resize()
    window.addEventListener('resize', resize)

    const lerp = (a: number, b: number, t: number) => a + (b - a) * Math.min(Math.max(t, 0), 1)
    const ease = (t: number) => 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3)

    // 화면 점(px) → 새가 나는 깊이(z = TURN_Z)의 점. 패널 자리로 정확히 날아가려고 쓴다
    const TURN_Z = -5 // 앞으로 나아가며 도는 곡선이 되도록 착지 자리(z = 0)보다 깊게
    const onPlane = (px: { x: number; y: number }) => {
      const r = host.getBoundingClientRect()
      const ndc = new THREE.Vector3(
        ((px.x - r.left) / Math.max(r.width, 1)) * 2 - 1,
        -((px.y - r.top) / Math.max(r.height, 1)) * 2 + 1,
        0.5,
      ).unproject(camera)
      const dir = ndc.sub(camera.position).normalize()
      const k = (TURN_Z - camera.position.z) / dir.z
      return camera.position.clone().add(dir.multiplyScalar(k))
    }
    let exited = false

    let raf = 0
    const tick = (now: number) => {
      const m = modeRef.current
      const since = stillRef.current ? 10 : (now - changedAt.current) / 1000
      const t = stillRef.current ? 0 : now / 1000
      bird.visible = m !== 'hidden'
      shadow.visible = bird.visible
      // 높이(1 = 하늘, 0 = 땅). 그림자만 이 값을 쓴다
      let alt = 1

      if (m === 'fly') {
        // 던진 직후 화면 아래 가까이에서 → 비행 자리로
        const k = ease(since / 0.5)
        bird.position.set(0, lerp(-1.6, -0.45, k) + Math.sin(t * 3) * 0.06, lerp(2.2, 0, k))
        // 날갯짓 리듬: 퍼덕 세 번 → 활공
        const cycle = t % 1.1
        const flap = cycle < 0.6 ? Math.sin(cycle * Math.PI * 5) * 0.75 : 0.12
        const flutter = Math.sin(t * 55) * 0.03 // 종이 날개 떨림
        left.rotation.z = flap + flutter
        right.rotation.z = -flap - flutter
        bird.rotation.order = 'XYZ'
        bird.rotation.set(0.08, 0, Math.sin(t * 1.3) * 0.14) // 몸 기울기(뱅킹)
        bird.scale.setScalar(1)
      } else if (m === 'dive') {
        const k = ease(since / 0.4)
        left.rotation.z = lerp(left.rotation.z, -0.55, k)
        right.rotation.z = lerp(right.rotation.z, 0.55, k)
        bird.rotation.set(lerp(0.08, -0.45, k), 0, Math.sin(t * 9) * 0.03)
        bird.position.set(Math.sin(t * 23) * 0.015, -0.45 + Math.sin(t * 31) * 0.015, 0)
        alt = lerp(1, 0.55, ease(since / 0.6))
      } else if (m === 'land' || m === 'exit') {
        // 한 곡선(3차 베지어): 급강하가 끝난 자리 → 앞으로 내려앉듯 → 오른쪽으로 돌아 패널 자리로.
        // 속도는 처음이 빠르고 끝이 느리다(ease-out) — 처음 속도가 0 이면 착지에서 멈칫해 보인다
        const raw = stillRef.current ? 1 : (now - turnAt.current) / 1000 / TURN_S
        const s = Math.min(Math.max(raw, 0), 1)
        const u = 1 - (1 - s) * (1 - s)
        const to = exitRef.current.to
          ? onPlane(exitRef.current.to)
          : new THREE.Vector3(3.5, 0.6, TURN_Z)
        const curve = new THREE.CubicBezierCurve3(
          new THREE.Vector3(0, -0.45, 0), // 급강하가 끝난 자리
          new THREE.Vector3(0, -0.4, -2.6), // 급강하 방향(-z)을 이어받는다
          new THREE.Vector3(to.x * 0.15, to.y * 0.5, TURN_Z - 0.6),
          to,
        )
        bird.position.copy(curve.getPoint(u))
        // 머리는 나아가는 쪽을 본다. 새의 앞은 -z — 오른쪽(+x)으로 갈수록 머리가 오른쪽으로 돈다
        const dir = curve.getTangent(Math.min(u, 0.999))
        const yaw = Math.atan2(-dir.x, -dir.z)
        // 오른쪽으로 돌 때는 오른 날개가 아래로(시계 방향 기울기). 도는 가운데서 가장 크게
        const bank = -Math.sin(Math.PI * Math.min(s * 1.2, 1)) * 0.75
        bird.rotation.order = 'YXZ' // 머리 방향 → 몸 숙임 → 몸 기울기 순서로 돈다
        bird.rotation.set(lerp(-0.45, 0.12, ease(s * 2)), yaw, bank)
        bird.scale.setScalar(lerp(1, 0.55, ease((s - 0.6) / 0.4)))
        // 활공하며 날개를 펴 두었다가 마지막에 접는다(종이가 되기 직전)
        const fold = ease((s - 0.65) / 0.35)
        const glide = Math.sin(Math.min(s / 0.3, 1) * Math.PI * 0.5) * 0.25
        left.rotation.z = lerp(glide, 1.15, fold)
        right.rotation.z = lerp(-glide, -1.15, fold)
        alt = lerp(0.55, 0.2, ease(s))
        if (m === 'exit' && s >= 1) {
          bird.visible = false
          if (!exited) {
            exited = true
            exitRef.current.done?.()
          }
        }
      }
      shadow.visible = bird.visible
      shadow.position.set(
        bird.position.x + 0.5 * alt,
        bird.position.y - 0.25 - 0.4 * alt,
        bird.position.z,
      )
      shadow.scale.setScalar(0.8 + 0.5 * alt)
      shadow.material.opacity = 0.12 + 0.22 * (1 - alt)
      renderer.render(scene, camera)
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)

    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
      // 다시 시작할 때마다 새로 만들므로 GPU 자원을 직접 돌려준다 (브라우저의 WebGL 컨텍스트 수에는 한도가 있다)
      scene.traverse((o) => {
        if (o instanceof THREE.Mesh) {
          o.geometry.dispose()
          ;(o.material as THREE.Material).dispose()
        }
      })
      shadow.material.map?.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [])

  return <div ref={hostRef} className="bird-overlay" aria-hidden="true" />
}
