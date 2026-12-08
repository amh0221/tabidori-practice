// 설계: notes/generative-ui.md
// 타비도리와의 대화 받기 — 착지 첫 화면(view)과 그 뒤 답장들(replies).
// 조각이 올 때마다 A2UI 메시지를 쌓아 렌더러(Screen)에 넘긴다. 차례마다 메시지를 따로 모은다 —
// 새 답이 화면을 다시 짜면 그 차례의 메시지만으로 새 화면을 그린다(이전 화면에 덧칠하지 않는다)
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, type ChatEvent, type CreatePlanRequest } from '../api/client'
import { readSse } from './sse'

export type FirstViewStatus = 'idle' | 'streaming' | 'done' | 'error'

/** 타비도리의 한 차례 */
export interface FirstView {
  status: FirstViewStatus
  /** 받은 A2UI 메시지. 새 조각이 오면 새 배열이 된다(렌더러가 다시 적용한다) */
  messages: unknown[]
  /** 부품 밖의 말. 글자 조각을 이어 붙인 것 */
  say: string
  error: string | null
}

/** 내 답장과 그에 대한 타비도리의 답 */
export interface Reply extends FirstView {
  me: string
}

const IDLE: FirstView = { status: 'idle', messages: [], say: '', error: null }

type Update = (f: (t: FirstView) => FirstView) => void

/** 스트림을 끝까지 읽어 한 차례에 적용한다 */
async function follow(body: ReadableStream<Uint8Array>, update: Update) {
  for await (const raw of readSse(body)) {
    const e = raw as ChatEvent
    if (e.type === 'a2ui') update((t) => ({ ...t, messages: [...t.messages, e.message] }))
    else if (e.type === 'say') update((t) => ({ ...t, say: t.say + e.text }))
    else if (e.type === 'error') update((t) => ({ ...t, status: 'error', error: e.detail }))
    else if (e.type === 'end') update((t) => (t.status === 'error' ? t : { ...t, status: 'done' }))
  }
  // 끝 조각 없이 닫혔으면 연결이 끊긴 것 — 받은 부품은 두고 알린다
  update((t) =>
    t.status === 'streaming' ? { ...t, status: 'error', error: '연결이 끊겼어요' } : t,
  )
}

const isConflict = (err: unknown) => err instanceof ApiError && err.status === 409

const startError = (err: unknown) =>
  isConflict(err) ? '이미 시작한 일정이에요' : '첫 화면을 불러오지 못했어요'

const sendError = (err: unknown) => {
  if (!(err instanceof ApiError)) return '답장을 보내지 못했어요'
  if (err.status === 409) return '타비도리가 아직 답하는 중이에요'
  if (err.status === 404) return '대화를 시작하지 못한 일정이에요. 처음부터 다시 해 주세요'
  return '답장을 보내지 못했어요'
}

export function useChat() {
  const [view, setView] = useState<FirstView>(IDLE)
  const [replies, setReplies] = useState<Reply[]>([])
  const abort = useRef<AbortController | null>(null)
  const plan = useRef('')
  // 화면(트레이)이 쓰는 일정 id. 새 일정을 만들면 바뀐다
  const [planId, setPlanId] = useState<string | null>(null)
  // 받는 중인가 — 상태(view · replies)는 다음 그리기 때 바뀌어서, 연달아 누른 두 번째를 막으려면 바로 바뀌는 값이 필요하다
  const busy = useRef(false)

  const open = () => {
    abort.current?.abort()
    const ctl = new AbortController()
    abort.current = ctl
    busy.current = true
    return ctl
  }

  /** 일정을 만들고(POST /api/plans) 그 일정으로 첫 화면을 받는다.
   * again 이면 방금 일정으로 다시 받는다. 그 일정이 이미 대화를 시작했으면(409 — 연결이 끊겨 스레드가 남음) 새로 만든다 */
  const start = useCallback(async (seed: CreatePlanRequest, wish: string | null, again = false) => {
    const ctl = open()
    const body = wish ? { wish } : {}
    setReplies([])
    setView({ ...IDLE, status: 'streaming' })
    const fresh = async () => {
      plan.current = '' // 만들기에 실패하면 예전 일정으로 답장이 가지 않게
      setPlanId(null)
      plan.current = (await api.createPlan(seed, ctl.signal)).plan_id
      setPlanId(plan.current)
      return api.startChat(plan.current, body, ctl.signal)
    }
    const reuse = async () => {
      try {
        return await api.startChat(plan.current, body, ctl.signal)
      } catch (err) {
        if (isConflict(err)) return fresh()
        throw err
      }
    }
    try {
      await follow(await (again && plan.current ? reuse() : fresh()), setView)
    } catch (err) {
      if (!ctl.signal.aborted) setView((v) => ({ ...v, status: 'error', error: startError(err) }))
    } finally {
      if (abort.current === ctl) busy.current = false
    }
  }, [])

  const send = useCallback(async (text: string) => {
    if (busy.current || !plan.current) return
    const ctl = open()
    setReplies((rs) => [...rs, { ...IDLE, me: text, status: 'streaming' }])
    // 받는 동안에는 보내지 못하므로 받는 차례는 언제나 마지막이다
    const update: Update = (f) =>
      setReplies((rs) => rs.map((r, i) => (i === rs.length - 1 ? { ...r, ...f(r) } : r)))
    try {
      await follow(await api.sendMessage(plan.current, { text }, ctl.signal), update)
    } catch (err) {
      if (!ctl.signal.aborted) update((t) => ({ ...t, status: 'error', error: sendError(err) }))
    } finally {
      if (abort.current === ctl) busy.current = false
    }
  }, [])

  const stop = useCallback(() => {
    abort.current?.abort()
    busy.current = false
  }, [])
  // 화면을 떠나면 받던 스트림을 끊는다
  useEffect(() => () => abort.current?.abort(), [])

  return { view, replies, start, send, stop, planId }
}
