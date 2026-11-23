// 종이새 — 지도 위에 겹친 투명 three.js 화면. 카메라가 새 바로 뒤를 따라가므로
// 새는 화면 아래쪽에 거의 고정되고, 움직임은 지도(구글 3D)가 맡는다 → 두 화면의 좌표를 맞출 필요가 없다
import { useEffect, useRef } from 'react'
import * as THREE from 'three'

export type BirdMode = 'hidden' | 'fly' | 'dive' | 'land'

interface Props {
  mode: BirdMode
  /** 동작 줄이기 설정이면 움직이지 않고 끝 자세만 그린다 */
  still?: boolean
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

function paperMesh(geo: THREE.BufferGeometry, color: number): THREE.Group {
  const group = new THREE.Group()
  const mat = new THREE.MeshLambertMaterial({ color, side: THREE.DoubleSide, flatShading: true })
  group.add(new THREE.Mesh(geo, mat))
  const edges = new THREE.LineSegments(
    new THREE.EdgesGeometry(geo),
    new THREE.LineBasicMaterial({ color: INK }),
  )
  group.add(edges)
  return group
}

/** 뒤에서 본 종이새. -z 쪽(화면 안쪽)을 향해 난다 */
function buildBird() {
  const bird = new THREE.Group()
  // 몸통: 마름모 두 장(위아래)으로 접힌 종이 느낌
  bird.add(paperMesh(tri([0, 0.12, 0.9], [0, 0, -0.9], [0.16, 0, 0]), PAPER))
  bird.add(paperMesh(tri([0, 0.12, 0.9], [0, 0, -0.9], [-0.16, 0, 0]), PAPER_SHADE))
  // 꼬리
  bird.add(paperMesh(tri([0, 0.05, 0.6], [0.12, 0.25, 1.15], [-0.12, 0.25, 1.15]), PAPER_SHADE))
  // 날개: 어깨(원점)에 축을 둔 그룹을 돌려 날갯짓
  const left = new THREE.Group()
  left.add(paperMesh(tri([0, 0, -0.35], [0, 0, 0.35], [-1.6, 0.15, 0.25]), PAPER))
  left.position.set(-0.08, 0.05, 0)
  const right = new THREE.Group()
  right.add(paperMesh(tri([0, 0, -0.35], [0, 0, 0.35], [1.6, 0.15, 0.25]), PAPER_SHADE))
  right.position.set(0.08, 0.05, 0)
  bird.add(left, right)
  return { bird, left, right }
}

function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas')
    return Boolean(c.getContext('webgl2') ?? c.getContext('webgl'))
  } catch {
    return false
  }
}

export default function BirdOverlay({ mode, still = false }: Props) {
  const hostRef = useRef<HTMLDivElement>(null)
  const modeRef = useRef<BirdMode>(mode)
  const changedAt = useRef(0)
  const stillRef = useRef(still)
  useEffect(() => {
    stillRef.current = still
  }, [still])

  useEffect(() => {
    modeRef.current = mode
    changedAt.current = performance.now()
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

    const { bird, left, right } = buildBird()
    bird.visible = false
    scene.add(bird)

    const resize = () => {
      const { clientWidth: w, clientHeight: h } = host
      renderer.setSize(w, h, false)
      camera.aspect = w / Math.max(h, 1)
      camera.updateProjectionMatrix()
    }
    resize()
    window.addEventListener('resize', resize)

    const lerp = (a: number, b: number, t: number) => a + (b - a) * Math.min(Math.max(t, 0), 1)
    const ease = (t: number) => 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3)

    let raf = 0
    const tick = (now: number) => {
      const m = modeRef.current
      const since = stillRef.current ? 10 : (now - changedAt.current) / 1000
      const t = stillRef.current ? 0 : now / 1000
      bird.visible = m !== 'hidden'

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
        bird.rotation.set(0.08, 0, Math.sin(t * 1.3) * 0.14) // 몸 기울기(뱅킹)
        bird.scale.setScalar(1)
      } else if (m === 'dive') {
        const k = ease(since / 0.4)
        left.rotation.z = lerp(left.rotation.z, -0.55, k)
        right.rotation.z = lerp(right.rotation.z, 0.55, k)
        bird.rotation.set(lerp(0.08, -0.45, k), 0, Math.sin(t * 9) * 0.03)
        bird.position.set(Math.sin(t * 23) * 0.015, -0.45 + Math.sin(t * 31) * 0.015, 0)
      } else if (m === 'land') {
        // 카메라가 빠지며 새가 멀어지고 작아진다
        const k = ease(since / 0.6)
        bird.position.set(0, lerp(-0.45, -0.15, k), lerp(0, -3, k))
        bird.rotation.set(lerp(-0.45, 0.4, k), 0, 0) // 살짝 들어 등이 보이게
        const open = Math.sin(Math.min(since / 0.6, 1) * Math.PI) * 0.6
        left.rotation.z = open * 0.5
        right.rotation.z = -open * 0.5
      }
      renderer.render(scene, camera)
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)

    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
      // 다시 시작할 때마다 새로 만들므로 GPU 자원을 직접 돌려준다 (브라우저의 WebGL 컨텍스트 수에는 한도가 있다)
      scene.traverse((o) => {
        if (o instanceof THREE.Mesh || o instanceof THREE.LineSegments) {
          o.geometry.dispose()
          ;(o.material as THREE.Material).dispose()
        }
      })
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [])

  return <div ref={hostRef} className="bird-overlay" aria-hidden="true" />
}
