// 종이새 — 지도 위에 겹친 투명 three.js 화면. 카메라가 새 바로 뒤를 따라가므로
// 새는 화면 아래쪽에 거의 고정되고, 움직임은 지도가 맡는다 → 두 화면의 좌표를 맞출 필요가 없다
import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js'
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js'
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js'
import { type Rect, TURN_S, UNFOLD_S } from './panel'

/** exit: 착지에서 멈추지 않고 오른쪽으로 선회해 대화 패널 자리로 가서, 새 자체가 패널 크기의 종이로 펼쳐진다 */
export type BirdMode = 'hidden' | 'fly' | 'dive' | 'land' | 'exit'

interface Props {
  mode: BirdMode
  /** 동작 줄이기 설정이면 움직이지 않고 끝 자세만 그린다 */
  still?: boolean
  /** exit 의 도착 자리(화면 px) — 대화 패널. 가운데로 날아가 이 크기로 펼쳐진다 */
  panel?: Rect
  /** 다 펼쳐졌을 때 한 번. 이때 진짜 패널(HTML)과 바꾼다 — 마지막 장면은 패널과 같은 자리 · 같은 색이다 */
  onExited?: () => void
}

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
  // 펼칠 때 쓰는 조각. 만드는 순서 그대로: 몸통 위 · 몸통 아래 · 꼬리 · 왼 날개 · 오른 날개
  const pieces: THREE.Mesh[] = []
  const piece = (geo: THREE.BufferGeometry, color: number) => {
    const g = paperMesh(geo, color, fold)
    pieces.push(g.children[0] as THREE.Mesh)
    return g
  }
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
  return { bird, left, right, pieces }
}

type Tri = [THREE.Vector3, THREE.Vector3, THREE.Vector3]

/**
 * 펼치기 순서(초, 펼치기 시작부터). 새가 작게 접힌 편지가 되고 → 위 칸이 경첩처럼 젖혀지며 커지고 → 아래 칸이 젖혀진다.
 * 꼭짓점을 곧게 옮기기만 하면 조각이 늘어나며 X 자 선이 생겨 종이로 안 보인다(12/02 현우 "굉장히 어색함") —
 * 종이는 접힌 선을 축으로 단단하게 돌아야 종이처럼 보인다
 */
const FOLD = { collapse: 0.25, top: [0.22, 0.55], bottom: [0.5, 0.85], grow: [0.25, 0.85] } as const
/** 접힌 편지의 크기(패널 대비) — 선회해 온 새와 비슷한 크기에서 시작한다 */
const FOLDED_SCALE = 0.22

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

export default function BirdOverlay({ mode, still = false, panel, onExited }: Props) {
  const hostRef = useRef<HTMLDivElement>(null)
  const modeRef = useRef<BirdMode>(mode)
  const changedAt = useRef(0)
  // 착지 곡선이 시작된 때. land → exit 로 바뀌어도 이어서 잰다(바뀌는 순간 멈칫하지 않게)
  const turnAt = useRef(0)
  const stillRef = useRef(still)
  useEffect(() => {
    stillRef.current = still
  }, [still])
  const exitRef = useRef({ panel, done: onExited })
  useEffect(() => {
    exitRef.current = { panel, done: onExited }
  }, [panel, onExited])
  // WebGL 이 없으면 새를 그리지 못한다 — 선회를 기다리지 않고 바로 패널을 연다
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
    const { bird, left, right, pieces } = buildBird(fold)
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

    // 펼치는 종이. 선회가 끝난 순간 새 조각의 실제 자리(월드 좌표)를 떠서 만든다
    type Part = {
      mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshLambertMaterial>
      lit: THREE.Color // 새 조각의 원래 색
      from: Tri
      to: Tri
    }
    type Panel = {
      mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshLambertMaterial>
      quad: THREE.Vector3[]
    }
    type Sheet = {
      parts: Part[] // 접히는 동안의 새 조각
      flat: THREE.Group // 편지: 가운데 칸 + 위 · 아래 칸
      middle: Panel
      top: Panel & { hinge: [THREE.Vector3, THREE.Vector3]; sign: number }
      bottom: Panel & { hinge: [THREE.Vector3, THREE.Vector3]; sign: number }
      center: THREE.Vector3
      folded: THREE.Vector3[] // 접힌 편지의 테두리
      lines: LineSegmentsGeometry
      ink: LineMaterial
    }
    let sheet: Sheet | null = null
    const paper = new THREE.Color(PAPER)
    const triOf = (m: THREE.Mesh): Tri => {
      const pos = m.geometry.getAttribute('position')
      const v = (i: number) =>
        new THREE.Vector3().fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld)
      return [v(0), v(1), v(2)]
    }
    const paperMat = () =>
      new THREE.MeshLambertMaterial({ color: PAPER, side: THREE.DoubleSide, flatShading: true })
    const quadMesh = () => {
      const geo = new THREE.BufferGeometry()
      geo.setAttribute('position', new THREE.Float32BufferAttribute(new Array(12).fill(0), 3))
      geo.setIndex([0, 1, 2, 0, 2, 3])
      return new THREE.Mesh(geo, paperMat())
    }
    const setQuad = (mesh: THREE.Mesh, q: THREE.Vector3[]) => {
      const attr = mesh.geometry.getAttribute('position') as THREE.BufferAttribute
      q.forEach((v, i) => attr.setXYZ(i, v.x, v.y, v.z))
      attr.needsUpdate = true
      mesh.geometry.computeBoundingSphere()
    }
    // 경첩(a → b)을 축으로 점을 돌린다
    const turn = (v: THREE.Vector3, [a, b]: [THREE.Vector3, THREE.Vector3], angle: number) => {
      const axis = b.clone().sub(a).normalize()
      return v.clone().sub(a).applyAxisAngle(axis, angle).add(a)
    }
    const makeSheet = (r: Rect): Sheet => {
      bird.updateMatrixWorld(true)
      const px = (x: number, y: number) =>
        onPlane({ x: r.left + r.width * x, y: r.top + r.height * y })
      const [TL, TR, R1, L1, R2, L2, BR, BL] = [
        px(0, 0),
        px(1, 0),
        px(1, 1 / 3),
        px(0, 1 / 3),
        px(1, 2 / 3),
        px(0, 2 / 3),
        px(1, 1),
        px(0, 1),
      ]
      const center = px(0.5, 0.5)
      const small = (v: THREE.Vector3) =>
        v.clone().sub(center).multiplyScalar(FOLDED_SCALE).add(center)
      // 새 조각 다섯 장은 접힌 편지(= 작은 가운데 칸)로 모인다
      const [a, b, c, d] = [small(L1), small(R1), small(R2), small(L2)]
      const fan: Tri[] = [
        [center, b, a],
        [center, c, b],
        [center, d, c],
        [center, a, d],
        [center, b, a],
      ]
      const group = new THREE.Group()
      const parts = pieces.map((src, i): Part => {
        const geo = new THREE.BufferGeometry()
        geo.setAttribute('position', new THREE.Float32BufferAttribute(new Array(9).fill(0), 3))
        const lit = (src.material as THREE.MeshLambertMaterial).color.clone()
        const mat = new THREE.MeshLambertMaterial({
          color: lit,
          side: THREE.DoubleSide,
          flatShading: true,
        })
        const mesh = new THREE.Mesh(geo, mat)
        group.add(mesh)
        const from = triOf(src)
        return { mesh, lit, from, to: fan[i] ?? from }
      })
      const flat = new THREE.Group()
      flat.visible = false
      const panel = (quad: THREE.Vector3[]): Panel => {
        const mesh = quadMesh()
        flat.add(mesh)
        return { mesh, quad }
      }
      // 젖혀질 때 화면 쪽으로 들리는 방향을 고른다(반대로 돌면 지도 밑으로 파고든다)
      const lift = (
        quad: THREE.Vector3[],
        hinge: [THREE.Vector3, THREE.Vector3],
        far: THREE.Vector3,
      ) => {
        const up = turn(far, hinge, Math.PI / 2).distanceTo(camera.position)
        const down = turn(far, hinge, -Math.PI / 2).distanceTo(camera.position)
        return { ...panel(quad), hinge, sign: up < down ? 1 : -1 }
      }
      const middle = panel([L1, R1, R2, L2])
      const top = lift([L1, R1, TR, TL], [L1, R1], TL)
      const bottom = lift([L2, R2, BR, BL], [L2, R2], BL)
      group.add(flat)
      const ink = new LineMaterial({ color: INK, linewidth: FOLD_WIDTH_PX, transparent: true })
      ink.resolution.copy(fold.resolution)
      const lines = new LineSegmentsGeometry()
      group.add(new LineSegments2(lines, ink))
      scene.add(group)
      return { parts, flat, middle, top, bottom, center, lines, ink, folded: [a, b, c, d] }
    }
    const span = (t: number, [a, b]: readonly [number, number]) => ease((t - a) / (b - a))
    const drawSheet = (sh: Sheet, t: number) => {
      const seg: number[] = []
      const edges = (pts: THREE.Vector3[]) =>
        pts.forEach((p, i) => {
          const q = pts[(i + 1) % pts.length] ?? p
          seg.push(p.x, p.y, p.z, q.x, q.y, q.z)
        })
      if (t < FOLD.collapse) {
        // 1) 새가 작은 편지로 접힌다
        const k = ease(t / FOLD.collapse)
        for (const part of sh.parts) {
          const [a, b, c] = [0, 1, 2].map((j) =>
            part.from[j as 0 | 1 | 2].clone().lerp(part.to[j as 0 | 1 | 2], k),
          )
          if (!a || !b || !c) continue
          const attr = part.mesh.geometry.getAttribute('position') as THREE.BufferAttribute
          attr.setXYZ(0, a.x, a.y, a.z)
          attr.setXYZ(1, b.x, b.y, b.z)
          attr.setXYZ(2, c.x, c.y, c.z)
          attr.needsUpdate = true
          part.mesh.geometry.computeBoundingSphere()
          part.mesh.material.color.copy(part.lit).lerp(paper, k)
          // 다 모여 갈 때는 조각 사이 선을 그리지 않는다 — 접힌 편지의 테두리만(가운데 X 자가 보이지 않게)
          if (k < 0.7) edges([a, b, c])
        }
        if (k >= 0.7) edges(sh.folded)
      } else {
        // 2) 편지가 커지며 위 칸 → 아래 칸 순서로 경첩을 축으로 젖혀진다
        for (const part of sh.parts) part.mesh.visible = false
        sh.flat.visible = true
        const scale = THREE.MathUtils.lerp(FOLDED_SCALE, 1, span(t, FOLD.grow))
        const at = (v: THREE.Vector3) =>
          v.clone().sub(sh.center).multiplyScalar(scale).add(sh.center)
        const mid = sh.middle.quad.map(at)
        setQuad(sh.middle.mesh, mid)
        edges(mid)
        // 접힌 칸은 가운데 칸 바로 위에 살짝 떠 있다(겹쳐 깜박이지 않게). 나중에 펴는 아래 칸이 바깥
        for (const [flap, range, gap] of [
          [sh.top, FOLD.top, 0.03],
          [sh.bottom, FOLD.bottom, 0.07],
        ] as const) {
          const angle = (Math.PI - gap) * (1 - span(t, range)) * flap.sign
          const hinge: [THREE.Vector3, THREE.Vector3] = [at(flap.hinge[0]), at(flap.hinge[1])]
          const q = flap.quad.map((v) => turn(at(v), hinge, angle))
          setQuad(flap.mesh, q)
          edges(q)
        }
        // 젖혀진 칸이 빛을 덜 받아 회색 판지처럼 보이지 않게 반은 스스로 빛나게 둔다.
        // 끝에서는 빛과 상관없이 종이색 그대로 — 진짜 패널과 바꿀 때 색이 튀지 않게
        const k = span(t, [UNFOLD_S - 0.2, UNFOLD_S])
        for (const m of [sh.middle.mesh, sh.top.mesh, sh.bottom.mesh]) {
          m.material.color.copy(paper).multiplyScalar(0.5 * (1 - k))
          m.material.emissive.copy(paper).multiplyScalar(0.5 + 0.5 * k)
        }
      }
      sh.lines.setPositions(seg)
      // 접힌 선은 마지막에 흐려진다 — 진짜 패널에는 선이 없다
      sh.ink.opacity = 1 - span(t, [UNFOLD_S - 0.15, UNFOLD_S])
    }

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
        const r = exitRef.current.panel
        const to = r
          ? onPlane({ x: r.left + r.width / 2, y: r.top + r.height / 2 })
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
        if (m === 'exit' && raw >= 1) {
          // 선회가 끝난 자리에서 새 자체가 패널 크기의 종이로 펼쳐진다
          bird.visible = false
          if (!sheet && r) sheet = makeSheet(r)
          const u2 = stillRef.current ? UNFOLD_S : raw * TURN_S - TURN_S
          if (sheet) drawSheet(sheet, u2)
          if (!exited && (!sheet || u2 >= UNFOLD_S)) {
            exited = true
            exitRef.current.done?.()
          }
        }
      }
      shadow.visible = bird.visible
      if (sheet) sheet.ink.resolution.copy(fold.resolution)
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
      fold.dispose()
      sheet?.ink.dispose()
      sheet?.lines.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [])

  return <div ref={hostRef} className="bird-overlay" aria-hidden="true" />
}
