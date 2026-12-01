// 설계: notes/generative-ui.md
// 착지 직후 첫 화면 받기. 조각이 올 때마다 A2UI 메시지를 쌓아 렌더러(Screen)에 넘긴다
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, type ChatEvent } from '../api/client'
import { readSse } from './sse'

export type FirstViewStatus = 'idle' | 'streaming' | 'done' | 'error'

export interface FirstView {
  status: FirstViewStatus
  /** 받은 A2UI 메시지. 새 조각이 오면 새 배열이 된다(렌더러가 다시 적용한다) */
  messages: unknown[]
  /** 부품 밖의 말. 글자 조각을 이어 붙인 것 */
  say: string
  error: string | null
}

const IDLE: FirstView = { status: 'idle', messages: [], say: '', error: null }

export function useFirstView() {
  const [view, setView] = useState<FirstView>(IDLE)
  const abort = useRef<AbortController | null>(null)

  const start = useCallback(async (planId: string, wish: string | null) => {
    abort.current?.abort()
    const ctl = new AbortController()
    abort.current = ctl
    setView({ ...IDLE, status: 'streaming' })
    try {
      const body = await api.startChat(planId, wish ? { wish } : {}, ctl.signal)
      for await (const raw of readSse(body)) {
        const e = raw as ChatEvent
        if (e.type === 'a2ui') setView((v) => ({ ...v, messages: [...v.messages, e.message] }))
        else if (e.type === 'say') setView((v) => ({ ...v, say: v.say + e.text }))
        else if (e.type === 'error') setView((v) => ({ ...v, status: 'error', error: e.detail }))
        else if (e.type === 'end')
          setView((v) => (v.status === 'error' ? v : { ...v, status: 'done' }))
      }
      // 끝 조각 없이 닫혔으면 연결이 끊긴 것 — 받은 부품은 두고 알린다
      setView((v) =>
        v.status === 'streaming' ? { ...v, status: 'error', error: '연결이 끊겼어요' } : v,
      )
    } catch (err) {
      if (ctl.signal.aborted) return
      const message =
        err instanceof ApiError && err.status === 409
          ? '이미 시작한 일정이에요'
          : '첫 화면을 불러오지 못했어요'
      setView((v) => ({ ...v, status: 'error', error: message }))
    }
  }, [])

  const stop = useCallback(() => abort.current?.abort(), [])
  // 화면을 떠나면 받던 스트림을 끊는다
  useEffect(() => () => abort.current?.abort(), [])

  return { view, start, stop }
}
