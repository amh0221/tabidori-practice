// C안 — 작은 렌더러. 등록표에 있는 부품만 그린다. 모르는 부품 · 빠진 자식 · 순환은 그리지 않고 알린다
import { createContext, type ReactNode, useContext } from 'react'
import { type ActionEvent, type Surface, resolve, toEvent } from './surface'

export interface PartProps {
  /** 값이 풀린 props(바인딩 → 데이터) */
  props: Record<string, unknown>
  /** 원래 props(이벤트를 만들 때 쓴다) */
  raw: Record<string, unknown>
  id: string
  child: (id: string) => ReactNode
  fire: (actionProp: string, extra?: Record<string, unknown>) => void
  data: Record<string, unknown>
}

export type Registry = Record<string, (p: PartProps) => ReactNode>

const Ctx = createContext<(e: ActionEvent) => void>(() => {})

const MAX_DEPTH = 12

function Node({
  surface,
  id,
  registry,
  depth,
}: {
  surface: Surface
  id: string
  registry: Registry
  depth: number
}) {
  const onAction = useContext(Ctx)
  // 문제는 그리기 전에 audit() 이 모은다. 여기서는 그리지 않고 넘어가기만 한다
  const c = surface.components.get(id)
  if (!c || depth > MAX_DEPTH) return null
  const Part = registry[c.component]
  if (!Part) return <p className="gp-note caution">이 부분은 보여 드릴 수 없어요</p>
  const raw = Object.fromEntries(Object.entries(c).filter(([k]) => k !== 'id' && k !== 'component'))
  const props = Object.fromEntries(
    Object.entries(raw).map(([k, v]) => [k, resolve(v, surface.data)]),
  )
  return (
    <Part
      id={id}
      props={props}
      raw={raw}
      data={surface.data}
      child={(cid) => (
        <Node key={cid} surface={surface} id={cid} registry={registry} depth={depth + 1} />
      )}
      fire={(name, extra) => {
        const e = toEvent(raw[name], surface.data, id, extra)
        if (e) onAction(e)
      }}
    />
  )
}

export default function MiniSurface(p: {
  surface: Surface
  registry: Registry
  onAction: (e: ActionEvent) => void
}) {
  return (
    <Ctx.Provider value={p.onAction}>
      <Node surface={p.surface} id="root" registry={p.registry} depth={0} />
    </Ctx.Provider>
  )
}
