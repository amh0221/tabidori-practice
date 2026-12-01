import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useFirstView } from './useFirstView'

const sse = (...events: object[]) =>
  new Response(events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join(''), {
    headers: { 'Content-Type': 'text/event-stream' },
  })

const create = {
  version: '1.0',
  createSurface: { surfaceId: 's', catalogId: 'x', components: [] },
}

describe('첫 화면 받기', () => {
  afterEach(() => vi.restoreAllMocks())

  it('메시지는 쌓고, 말은 이어 붙이고, 끝 조각에서 done', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      sse(
        { type: 'say', text: '단풍' },
        { type: 'say', text: '부터 볼게요' },
        { type: 'a2ui', message: create },
        { type: 'end' },
      ),
    )
    const { result } = renderHook(() => useFirstView())
    await act(() => result.current.start('p1', '단풍'))
    expect(result.current.view).toEqual({
      status: 'done',
      messages: [create],
      say: '단풍부터 볼게요',
      error: null,
    })
    const [url, init] = vi.mocked(fetch).mock.calls[0]!
    expect(String(url)).toMatch(/\/api\/plans\/p1\/chat\/start$/)
    expect(init?.body).toBe(JSON.stringify({ wish: '단풍' }))
  })

  it('오류 조각이 오면 받은 부품은 두고 문장을 보인다', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      sse({ type: 'a2ui', message: create }, { type: 'error', detail: '실패' }, { type: 'end' }),
    )
    const { result } = renderHook(() => useFirstView())
    await act(() => result.current.start('p1', null))
    expect(result.current.view.status).toBe('error')
    expect(result.current.view.error).toBe('실패')
    expect(result.current.view.messages).toHaveLength(1)
  })

  it('끝 조각 없이 닫히면 끊긴 것으로 본다', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(sse({ type: 'a2ui', message: create }))
    const { result } = renderHook(() => useFirstView())
    await act(() => result.current.start('p1', null))
    expect(result.current.view.error).toBe('연결이 끊겼어요')
  })

  it('409 는 이미 시작한 일정', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 409 }))
    const { result } = renderHook(() => useFirstView())
    await act(() => result.current.start('p1', null))
    expect(result.current.view.error).toBe('이미 시작한 일정이에요')
  })
})
