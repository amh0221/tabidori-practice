import type { Registry } from './SurfaceView'
import { apply, audit, empty, isFatal } from './surfaceState'

/** 메시지를 모두 적용하고 그리기 전에 검사한다 */
export function build(messages: unknown[], registry: Registry, catalogId: string) {
  const state = apply(empty(), messages, catalogId)
  const known = new Set(Object.keys(registry))
  const audits = [...state.surfaces.values()].map((s) => [s.id, audit(s, known)] as const)
  return {
    surfaces: [...state.surfaces.values()],
    problems: [...state.errors, ...audits.flatMap(([, e]) => e)],
    // 순환 · root 없음은 그 자리만 비울 수 없다 — 화면째 대체한다
    blocked: new Set(audits.filter(([, e]) => e.some(isFatal)).map(([id]) => id)),
  }
}
