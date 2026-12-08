// 갤러리의 실시간 칸 — 진짜 에이전트에게 첫 화면을 받아 그린다(개발 전용).
// 누를 때마다 교토 · 날짜 없음 일정을 새로 만든다
import { useEffect, useRef, useState } from 'react'
import { api } from '../../api/client'
import { registry } from '../../catalog/registry'
import { CATALOG_ID } from '../../catalog/types'
import Screen from '../../renderer/Screen'
import type { ActionEvent } from '../../renderer/surfaceState'
import { useChat } from '../../stream/useChat'

export default function LiveFirstView(p: {
  onAction: (e: ActionEvent) => void
  onProblems: (problems: string[]) => void
}) {
  const { view, start } = useChat()
  const [wish, setWish] = useState('단풍이랑 말차')
  const [times, setTimes] = useState<{ first?: number; total?: number }>({})
  const t0 = useRef(0)
  const [kyoto, setKyoto] = useState<number | null>(null)
  useEffect(() => {
    api
      .areas()
      .then((list) => setKyoto(list.find((a) => a.name === '교토')?.area_id ?? null))
      .catch(() => setKyoto(null))
  }, [])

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
          if (kyoto !== null) void start({ area_id: kyoto, date: null }, wish.trim() || null)
        }}
      >
        <label>
          하고 싶은 것 <input value={wish} onChange={(e) => setWish(e.target.value)} />
        </label>
        <button type="submit" disabled={view.status === 'streaming' || kyoto === null}>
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
