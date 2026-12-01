// 갤러리의 실시간 칸 — 진짜 에이전트에게 첫 화면을 받아 그린다(개발 전용).
// 일정 저장소가 생기기 전이라 누를 때마다 새 일정 id 를 만든다. 서버는 어느 일정이든 교토로 본다
import { useEffect, useRef, useState } from 'react'
import { registry } from '../../catalog/registry'
import { CATALOG_ID } from '../../catalog/types'
import Screen from '../../renderer/Screen'
import type { ActionEvent } from '../../renderer/surfaceState'
import { useFirstView } from '../../stream/useFirstView'

export default function LiveFirstView(p: {
  onAction: (e: ActionEvent) => void
  onProblems: (problems: string[]) => void
}) {
  const { view, start } = useFirstView()
  const [wish, setWish] = useState('단풍이랑 말차')
  const [times, setTimes] = useState<{ first?: number; total?: number }>({})
  const t0 = useRef(0)

  // 첫 부품까지 · 끝까지 걸린 시간 — 착지 연출(4초) 안에 첫 부품이 보이는지 눈으로 잰다
  useEffect(() => {
    if (view.messages.length === 1 && times.first === undefined)
      setTimes((t) => ({ ...t, first: performance.now() - t0.current }))
  }, [view.messages.length, times.first])
  useEffect(() => {
    if ((view.status === 'done' || view.status === 'error') && times.total === undefined)
      setTimes((t) => ({ ...t, total: performance.now() - t0.current }))
  }, [view.status, times.total])

  const sec = (ms?: number) => (ms === undefined ? '—' : `${(ms / 1000).toFixed(1)}초`)

  return (
    <div className="gallery-live">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          t0.current = performance.now()
          setTimes({})
          void start(crypto.randomUUID(), wish.trim() || null)
        }}
      >
        <label>
          하고 싶은 것 <input value={wish} onChange={(e) => setWish(e.target.value)} />
        </label>
        <button type="submit" disabled={view.status === 'streaming'}>
          첫 화면 받기
        </button>
        <span role="status">
          {view.status} · 첫 부품 {sec(times.first)} · 끝 {sec(times.total)}
        </span>
      </form>
      {view.say && <p className="gallery-say">{view.say}</p>}
      {view.error && <p className="part-fallback">{view.error}</p>}
      <Screen
        messages={view.messages}
        registry={registry}
        catalogId={CATALOG_ID}
        onAction={p.onAction}
        // 받는 중에는 아직 안 온 자식이 "없는 부품"으로 잡힌다 — 다 받은 뒤에만 기록한다
        onProblems={view.status === 'streaming' ? undefined : p.onProblems}
      />
    </div>
  )
}
