// 설계: notes/generative-ui.md
// A2UI 1.0 메시지 중 우리가 쓰는 부분만 받는 처리기 — 그리기와 분리된 순수 함수.
// 받는 것: createSurface(components · dataModel 포함) · updateComponents · updateDataModel · deleteSurface
// 받지 않는 것: 함수 호출 값, 템플릿 자식 목록, 다른 카탈로그 — 오류로 모아 그 자리를 대체 화면으로 둔다

export interface Component {
  id: string
  component: string
  [prop: string]: unknown
}

export interface Surface {
  id: string
  components: Map<string, Component>
  data: Record<string, unknown>
}

export interface SurfaceState {
  surfaces: Map<string, Surface>
  errors: string[]
}

export const empty = (): SurfaceState => ({ surfaces: new Map(), errors: [] })

type Msg = Record<string, unknown> & { version?: string }

/** 메시지를 적용한 새 상태. 받은 상태는 바꾸지 않는다(React 상태로 그대로 쓴다) */
export function apply(prev: SurfaceState, msgs: unknown[], catalogId: string): SurfaceState {
  const surfaces = new Map(prev.surfaces)
  const errors = [...prev.errors]
  for (const raw of msgs) {
    const m = raw as Msg
    if (m.version !== '1.0') {
      errors.push(`버전 ${String(m.version)} 은 받지 않아요`)
      continue
    }
    const create = m.createSurface as
      | { surfaceId: string; catalogId: string; components?: Component[]; dataModel?: object }
      | undefined
    const update = m.updateComponents as { surfaceId: string; components: Component[] } | undefined
    const data = m.updateDataModel as
      { surfaceId: string; path?: string; value?: unknown } | undefined
    const del = m.deleteSurface as { surfaceId: string } | undefined
    if (create) {
      if (create.catalogId !== catalogId) {
        errors.push(`모르는 카탈로그: ${create.catalogId}`)
        continue
      }
      // 1.0 규칙: 이미 있는 화면을 다시 만들지 않는다(바꿀 때는 updateComponents)
      if (surfaces.has(create.surfaceId)) {
        errors.push(`이미 있는 화면: ${create.surfaceId}`)
        continue
      }
      surfaces.set(create.surfaceId, {
        id: create.surfaceId,
        components: new Map((create.components ?? []).map((c) => [c.id, c])),
        data: { ...(create.dataModel as Record<string, unknown>) },
      })
    } else if (update) {
      const s = surfaces.get(update.surfaceId)
      if (!s) errors.push(`없는 화면에 부품: ${update.surfaceId}`)
      else {
        const components = new Map(s.components)
        for (const c of update.components) components.set(c.id, c)
        surfaces.set(s.id, { ...s, components })
      }
    } else if (data) {
      const s = surfaces.get(data.surfaceId)
      const path = data.path ?? '/'
      if (!s) errors.push(`없는 화면에 데이터: ${data.surfaceId}`)
      else if (segments(path).length === 0 && !isPlainObject(data.value))
        errors.push('루트 데이터는 객체여야 해요')
      else surfaces.set(s.id, { ...s, data: setPath(s.data, path, data.value) })
    } else if (del) {
      surfaces.delete(del.surfaceId)
    } else {
      errors.push(`모르는 메시지: ${Object.keys(m).join(', ')}`)
    }
  }
  return { surfaces, errors }
}

function segments(path: string): string[] {
  return path
    .split('/')
    .filter(Boolean)
    .map((s) => s.replace(/~1/g, '/').replace(/~0/g, '~'))
}

const FORBIDDEN = new Set(['__proto__', 'constructor', 'prototype'])

function isPlainObject(v: unknown): v is Record<string, unknown> {
  return v !== null && typeof v === 'object' && !Array.isArray(v)
}

/** 한 칸 복사 — 배열은 배열로(펼치면 {"0": …} 객체가 된다) */
function copyNode(v: unknown): Record<string, unknown> | unknown[] {
  if (Array.isArray(v)) return [...v]
  return isPlainObject(v) ? { ...v } : {}
}

export function getPath(data: unknown, path: string): unknown {
  let cur: unknown = data
  for (const k of segments(path)) {
    if (FORBIDDEN.has(k) || cur === null || typeof cur !== 'object') return undefined
    cur = (cur as Record<string, unknown>)[k]
  }
  return cur
}

/** 경로에 값을 넣은 새 데이터. 지나가는 칸만 복사하고(받은 데이터는 바꾸지 않는다) 배열은 배열로 둔다 */
function setPath(data: Record<string, unknown>, path: string, value: unknown) {
  const keys = segments(path)
  if (keys.length === 0) return { ...(value as Record<string, unknown>) }
  if (keys.some((k) => FORBIDDEN.has(k))) return data
  const root = { ...data }
  let cur = root as Record<string, unknown>
  keys.slice(0, -1).forEach((k) => {
    cur[k] = copyNode(cur[k])
    cur = cur[k] as Record<string, unknown>
  })
  cur[keys[keys.length - 1]!] = value
  return root
}

/** 값 하나를 풀어낸다: 글자 그대로 · {"@path"} 데이터 · 그 밖(함수 호출 등)은 undefined */
export function resolve(value: unknown, data: unknown): unknown {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    const v = value as Record<string, unknown>
    const path = v['@path'] ?? v.path
    if (typeof path === 'string') return getPath(data, path)
    if ('@call' in v || 'call' in v) return undefined
  }
  return value
}

/** 화면 전체를 그릴 수 없는 문제(그 자리 대체가 아니라 화면째 대체) */
export function isFatal(message: string): boolean {
  return message === 'root 가 없어요' || message.startsWith('순환')
}

/** 그리기 전에 검사: 모르는 부품 · 없는 자식 · 순환 · root 없음. 렌더 중에 오류를 알리지 않으려고 따로 둔다 */
export function audit(s: Surface, known: ReadonlySet<string>): string[] {
  const errors: string[] = []
  if (!s.components.has('root')) errors.push('root 가 없어요')
  const seen = new Set<string>()
  const walk = (id: string, trail: string[]) => {
    const c = s.components.get(id)
    if (!c) return errors.push(`없는 부품 id: ${id}`)
    if (trail.includes(id)) return errors.push(`순환: ${[...trail, id].join(' → ')}`)
    if (seen.has(id)) return
    seen.add(id)
    if (!known.has(c.component)) errors.push(`모르는 부품: ${c.component}`)
    const kids = c.children
    if (kids && !Array.isArray(kids)) errors.push(`템플릿 자식은 받지 않아요: ${id}`)
    for (const k of Array.isArray(kids) ? kids : []) walk(String(k), [...trail, id])
  }
  if (s.components.has('root')) walk('root', [])
  return errors
}

export interface ActionEvent {
  name: string
  context: Record<string, unknown>
  sourceComponentId: string
}

/** Action → 이벤트. context 안의 바인딩도 누르는 순간의 값으로 푼다.
 * 부품이 고른 값(칩 · 날짜)은 extra 로 붙인다 — 공식 A2UI 는 데이터 모델에 양방향으로 묶는 방식이다 */
export function toEvent(
  action: unknown,
  data: unknown,
  sourceComponentId: string,
  extra: Record<string, unknown> = {},
): ActionEvent | null {
  const ev = (action as { event?: { name: string; context?: Record<string, unknown> } })?.event
  if (!ev) return null
  const context = Object.fromEntries(
    Object.entries(ev.context ?? {}).map(([k, v]) => [k, resolve(v, data)]),
  )
  return { name: ev.name, context: { ...context, ...extra }, sourceComponentId }
}
