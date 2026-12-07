// 설계: notes/generative-ui.md
// 받은 메시지를 모두 적용해 화면들을 그린다. 메시지 배열이 바뀌면(끊어 받기) 다시 적용한다.
// 서버가 넣는 데이터(스팟 · 사실)도 updateDataModel 메시지로 같이 들어온다
import { useEffect, useMemo } from 'react'
import SurfaceView, { type Registry } from './SurfaceView'
import { build } from './build'
import type { ActionEvent } from './surfaceState'

export default function Screen(p: {
  messages: unknown[]
  registry: Registry
  catalogId: string
  onAction: (e: ActionEvent) => void
  /** 받지 못한 메시지 · 그리지 못한 부품. 사용자에게는 보이지 않는다 */
  onProblems?: (problems: string[]) => void
}) {
  const view = useMemo(
    () => build(p.messages, p.registry, p.catalogId),
    [p.messages, p.registry, p.catalogId],
  )
  const { onProblems } = p
  useEffect(() => {
    if (view.problems.length) onProblems?.(view.problems)
  }, [view, onProblems])
  return (
    <>
      {view.surfaces.map((s) =>
        view.blocked.has(s.id) ? (
          <p key={s.id} className="part-fallback">
            이 화면은 보여 드릴 수 없어요
          </p>
        ) : (
          <SurfaceView key={s.id} surface={s} registry={p.registry} onAction={p.onAction} />
        ),
      )}
    </>
  )
}
