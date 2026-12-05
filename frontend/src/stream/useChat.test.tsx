import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useChat } from './useChat'

const sse = (...events: object[]) =>
  new Response(events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join(''), {
    headers: { 'Content-Type': 'text/event-stream' },
  })

const create = {
  version: '1.0',
  createSurface: { surfaceId: 's', catalogId: 'x', components: [] },
}

describe('대화 받기', () => {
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
    const { result } = renderHook(() => useChat())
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
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start('p1', null))
    expect(result.current.view.status).toBe('error')
    expect(result.current.view.error).toBe('실패')
    expect(result.current.view.messages).toHaveLength(1)
  })

  it('끝 조각 없이 닫히면 끊긴 것으로 본다', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(sse({ type: 'a2ui', message: create }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start('p1', null))
    expect(result.current.view.error).toBe('연결이 끊겼어요')
  })

  it('409 는 이미 시작한 일정', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 409 }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start('p1', null))
    expect(result.current.view.error).toBe('이미 시작한 일정이에요')
  })

  it('답장은 착지한 일정으로 보내고, 차례마다 따로 쌓는다', async () => {
    const fetch = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(sse({ type: 'a2ui', message: create }, { type: 'end' }))
      .mockResolvedValueOnce(
        sse({ type: 'say', text: '실내로' }, { type: 'a2ui', message: create }, { type: 'end' }),
      )
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start('p1', null))
    await act(() => result.current.send('비 오면?'))
    expect(result.current.view.messages).toHaveLength(1)
    expect(result.current.replies).toEqual([
      { me: '비 오면?', status: 'done', say: '실내로', messages: [create], error: null },
    ])
    const [url, init] = fetch.mock.calls[1]!
    expect(String(url)).toMatch(/\/api\/plans\/p1\/chat$/)
    expect(init?.body).toBe(JSON.stringify({ text: '비 오면?' }))
  })

  it('받는 중에 또 보내면 무시한다', async () => {
    let finish: (r: Response) => void = () => {}
    const fetch = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(sse({ type: 'end' }))
      .mockReturnValueOnce(new Promise((r) => (finish = r)))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start('p1', null))
    let first: Promise<void> = Promise.resolve()
    act(() => {
      first = result.current.send('하나')
    })
    await act(() => result.current.send('둘'))
    expect(fetch).toHaveBeenCalledTimes(2)
    finish(sse({ type: 'end' }))
    await act(() => first)
    expect(result.current.replies.map((r) => r.me)).toEqual(['하나'])
  })

  it('답장이 409 면 답하는 중이라고 알린다', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(sse({ type: 'end' }))
      .mockResolvedValueOnce(new Response('{}', { status: 409 }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start('p1', null))
    await act(() => result.current.send('또'))
    expect(result.current.replies[0]?.error).toBe('타비도리가 아직 답하는 중이에요')
  })
})
