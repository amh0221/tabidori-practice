// 설계: notes/generative-ui.md
// 화면 하나를 root 부터 그린다. 등록표에 있는 부품만 그리고, 모르는 부품은 그 자리만 대체한다
import { createContext, type ReactNode, useContext } from 'react'
import { type ActionEvent, type Surface, resolve, toEvent } from './surfaceState'

export interface PartProps {
  /** 값이 풀린 props(바인딩 → 데이터). 에이전트 출력이라 타입을 믿지 않고 부품 쪽에서 좁힌다 */
  props: Record<string, unknown>
  /** 원래 props(이벤트를 만들 때 쓴다) */
  raw: Record<string, unknown>
  id: string
  child: (id: string) => ReactNode
  fire: (actionProp: string, extra?: Record<string, unknown>) => void
  data: Record<string, unknown>
}

export type PartRenderer = (p: PartProps) => ReactNode
export type Registry = Record<string, PartRenderer>

const OnAction = createContext<(e: ActionEvent) => void>(() => {})

// 순환은 audit() 이 먼저 막는다. 이 깊이는 그래도 새어 들어온 경우의 마지막 울타리
const MAX_DEPTH = 12

function Node(p: { surface: Surface; id: string; registry: Registry; depth: number }) {
  const onAction = useContext(OnAction)
  const c = p.surface.components.get(p.id)
  if (!c || p.depth > MAX_DEPTH) return null
  const Part = p.registry[c.component]
  if (!Part) return <p className="part-fallback">이 부분은 보여 드릴 수 없어요</p>
  const raw = Object.fromEntries(Object.entries(c).filter(([k]) => k !== 'id' && k !== 'component'))
  const props = Object.fromEntries(
    Object.entries(raw).map(([k, v]) => [k, resolve(v, p.surface.data)]),
  )
  return (
    <Part
      id={p.id}
      props={props}
      raw={raw}
      data={p.surface.data}
      child={(cid) => (
        <Node key={cid} surface={p.surface} id={cid} registry={p.registry} depth={p.depth + 1} />
      )}
      fire={(name, extra) => {
        const e = toEvent(raw[name], p.surface.data, p.id, extra)
        if (e) onAction(e)
      }}
    />
  )
}

export default function SurfaceView(p: {
  surface: Surface
  registry: Registry
  onAction: (e: ActionEvent) => void
}) {
  return (
    <OnAction.Provider value={p.onAction}>
      <Node surface={p.surface} id="root" registry={p.registry} depth={0} />
    </OnAction.Provider>
  )
}
