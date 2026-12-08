// 설계: notes/tray.md
// 트레이 — 서버가 진실. 바꿀 때마다 서버가 돌려준 트레이 전체로 다시 그린다(낙관적으로 먼저 그리지 않는다)
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, type TrayItem, type TrayResponse } from '../../api/client'

const EMPTY: TrayItem[] = []

/** 7곳째부터 한 번 — 하루에 다 못 돌 수 있다(서버 상한은 10곳) */
export const RECOMMENDED = 6

/** 방금 담은 곳과, 누른 카드의 자리 · 모양(날아가는 동안 그 카드를 그대로 보인다) */
export interface Landed {
  placeId: string
  from: DOMRect | null
  look: HTMLElement | null
}

export interface Tray {
  items: TrayItem[]
  /** 방금 담은 곳 — 화면이 그 집게로 카드를 날린다. 다 날면 done() */
  landed: Landed | null
  done(): void
  /** 안내 한 줄(이미 담음 · 가득 참 · 권장 수 · 실패) */
  notice: string | null
  has(placeId: string): boolean
  add(placeId: string, from: HTMLElement | null): Promise<void>
  remove(placeId: string): Promise<void>
  /** placeId 를 to 번째(0부터)로 옮긴다 */
  move(placeId: string, to: number): Promise<void>
}

const addError = (err: unknown) => {
  if (err instanceof ApiError && err.status === 409) return '이미 담은 곳이에요'
  if (err instanceof ApiError && err.status === 400) return '10곳까지 담을 수 있어요'
  return '담지 못했어요. 다시 눌러 주세요'
}

export function useTray(planId: string | null): Tray {
  const [tray, setTray] = useState<TrayResponse | null>(null)
  const [landed, setLanded] = useState<Tray['landed']>(null)
  const [notice, setNotice] = useState<string | null>(null)
  // 연달아 눌러도 한 번에 하나씩 — 서버 버전이 엇갈리지 않게
  const busy = useRef(false)
  // 권장 수 안내는 일정마다 한 번 — 이미 알린 일정 id
  const warned = useRef<string | null>(null)

  // 새 일정이면 빈 트레이에서 시작한다
  const [seen, setSeen] = useState(planId)
  if (seen !== planId) {
    setSeen(planId)
    setTray(null)
    setLanded(null)
    setNotice(null)
  }

  const items = tray?.items ?? EMPTY

  const run = useCallback(
    async (job: (id: string) => Promise<TrayResponse>, onError: (err: unknown) => void) => {
      if (!planId || busy.current) return null
      busy.current = true
      try {
        const next = await job(planId)
        setTray(next)
        return next
      } catch (err) {
        onError(err)
        return null
      } finally {
        busy.current = false
      }
    },
    [planId],
  )

  const add = useCallback(
    async (placeId: string, from: HTMLElement | null) => {
      const rect = from?.getBoundingClientRect() ?? null
      // 누른 순간의 카드 모양 — 담고 나면 카드가 「담음 ✓」로 바뀌므로 먼저 떠 둔다
      const look = from ? (from.cloneNode(true) as HTMLElement) : null
      setNotice(null)
      const next = await run(
        (id) => api.addToTray(id, placeId),
        (err) => setNotice(addError(err)),
      )
      if (!next) return
      setLanded({ placeId, from: rect, look })
      if (next.items.length > RECOMMENDED && warned.current !== planId) {
        warned.current = planId
        setNotice(`${RECOMMENDED}곳이 넘으면 하루에 다 못 돌 수도 있어요. 검증하기에서 확인해요`)
      }
    },
    [run, planId],
  )

  const remove = useCallback(
    async (placeId: string) => {
      setNotice(null)
      await run(
        (id) => api.removeFromTray(id, placeId),
        () => setNotice('빼지 못했어요. 다시 눌러 주세요'),
      )
    },
    [run],
  )

  const move = useCallback(
    async (placeId: string, to: number) => {
      const order = items.map((i) => i.place_id).filter((p) => p !== placeId)
      if (to < 0 || to > order.length) return
      order.splice(to, 0, placeId)
      if (order.every((p, i) => p === items[i]?.place_id)) return
      setNotice(null)
      await run(
        (id) => api.reorderTray(id, order, tray?.tray_version ?? 0),
        async (err) => {
          // 다른 탭 · 채팅이 먼저 바꿨다 — 최신 트레이로 다시 그리고 알린다
          if (err instanceof ApiError && err.status === 409 && planId) {
            setNotice('다른 곳에서 트레이가 바뀌어 최신으로 다시 불러왔어요')
            const fresh = await api.plan(planId).catch(() => null)
            if (fresh) setTray(fresh.tray)
          } else setNotice('순서를 바꾸지 못했어요')
        },
      )
    },
    [items, run, tray, planId],
  )

  // 일정이 바뀐 직후 서버의 트레이를 한 번 읽는다(다시 시도로 같은 일정이면 담은 게 남아 있다)
  useEffect(() => {
    if (!planId) return
    let on = true
    api
      .plan(planId)
      .then((p) => on && setTray((t) => t ?? p.tray))
      .catch(() => {})
    return () => {
      on = false
    }
  }, [planId])

  const has = useCallback((placeId: string) => items.some((i) => i.place_id === placeId), [items])
  const done = useCallback(() => setLanded(null), [])

  return { items, landed, done, notice, has, add, remove, move }
}
