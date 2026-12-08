import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useChat } from './useChat'

const sse = (...events: object[]) =>
  new Response(events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join(''), {
    headers: { 'Content-Type': 'text/event-stream' },
  })

const SEED = { area_id: 2, date: null }
const plan = (id = 'p1') => new Response(JSON.stringify({ plan_id: id }), { status: 201 })

const create = {
  version: '1.0',
  createSurface: { surfaceId: 's', catalogId: 'x', components: [] },
}

describe('대화 받기', () => {
  afterEach(() => vi.restoreAllMocks())

  it('메시지는 쌓고, 말은 이어 붙이고, 끝 조각에서 done', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(
        sse(
          { type: 'say', text: '단풍' },
          { type: 'say', text: '부터 볼게요' },
          { type: 'a2ui', message: create },
          { type: 'end' },
        ),
      )
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, '단풍'))
    expect(result.current.view).toEqual({
      status: 'done',
      messages: [create],
      say: '단풍부터 볼게요',
      error: null,
    })
    const [made, made_init] = vi.mocked(fetch).mock.calls[0]!
    expect(String(made)).toMatch(/\/api\/plans$/)
    expect(made_init?.body).toBe(JSON.stringify(SEED))
    expect(made_init?.credentials).toBe('include')
    const [url, init] = vi.mocked(fetch).mock.calls[1]!
    expect(String(url)).toMatch(/\/api\/plans\/p1\/chat\/start$/)
    expect(init?.credentials).toBe('include')
    expect(init?.body).toBe(JSON.stringify({ wish: '단풍' }))
  })

  it('오류 조각이 오면 받은 부품은 두고 문장을 보인다', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(
        sse({ type: 'a2ui', message: create }, { type: 'error', detail: '실패' }, { type: 'end' }),
      )
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    expect(result.current.view.status).toBe('error')
    expect(result.current.view.error).toBe('실패')
    expect(result.current.view.messages).toHaveLength(1)
  })

  it('끝 조각 없이 닫히면 끊긴 것으로 본다', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(sse({ type: 'a2ui', message: create }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    expect(result.current.view.error).toBe('연결이 끊겼어요')
  })

  it('409 는 이미 시작한 일정', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(new Response('{}', { status: 409 }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    expect(result.current.view.error).toBe('이미 시작한 일정이에요')
  })

  it('답장은 착지한 일정으로 보내고, 차례마다 따로 쌓는다', async () => {
    const fetch = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(sse({ type: 'a2ui', message: create }, { type: 'end' }))
      .mockResolvedValueOnce(
        sse({ type: 'say', text: '실내로' }, { type: 'a2ui', message: create }, { type: 'end' }),
      )
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    await act(() => result.current.send('비 오면?'))
    expect(result.current.view.messages).toHaveLength(1)
    expect(result.current.replies).toEqual([
      { me: '비 오면?', status: 'done', say: '실내로', messages: [create], error: null },
    ])
    const [url, init] = fetch.mock.calls[2]!
    expect(String(url)).toMatch(/\/api\/plans\/p1\/chat$/)
    expect(init?.body).toBe(JSON.stringify({ text: '비 오면?' }))
  })

  it('받는 중에 또 보내면 무시한다', async () => {
    let finish: (r: Response) => void = () => {}
    const fetch = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(sse({ type: 'end' }))
      .mockReturnValueOnce(new Promise((r) => (finish = r)))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    let first: Promise<void> = Promise.resolve()
    act(() => {
      first = result.current.send('하나')
    })
    await act(() => result.current.send('둘'))
    expect(fetch).toHaveBeenCalledTimes(3)
    finish(sse({ type: 'end' }))
    await act(() => first)
    expect(result.current.replies.map((r) => r.me)).toEqual(['하나'])
  })

  it('다시 시도는 같은 일정으로 받고, 그 일정이 이미 시작했으면(409) 새로 만든다', async () => {
    const fetch = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan('p1'))
      .mockResolvedValueOnce(new Response('{}', { status: 500 }))
      .mockResolvedValueOnce(sse({ type: 'end' }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    expect(result.current.view.status).toBe('error')
    await act(() => result.current.start(SEED, null, true))
    expect(result.current.view.status).toBe('done')
    expect(String(fetch.mock.calls[2]![0])).toMatch(/\/api\/plans\/p1\/chat\/start$/)

    fetch
      .mockResolvedValueOnce(new Response('{}', { status: 409 }))
      .mockResolvedValueOnce(plan('p2'))
      .mockResolvedValueOnce(sse({ type: 'end' }))
    await act(() => result.current.start(SEED, null, true))
    expect(result.current.view.status).toBe('done')
    const urls = fetch.mock.calls.slice(3).map(([u]) => String(u))
    expect(urls[0]).toMatch(/\/api\/plans\/p1\/chat\/start$/)
    expect(urls[1]).toMatch(/\/api\/plans$/)
    expect(urls[2]).toMatch(/\/api\/plans\/p2\/chat\/start$/)
  })

  it('일정을 못 만들면 첫 화면 오류, 답장은 보내지 않는다', async () => {
    const fetch = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 400 }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    expect(result.current.view.error).toBe('첫 화면을 불러오지 못했어요')
    await act(() => result.current.send('안녕'))
    expect(fetch).toHaveBeenCalledTimes(1)
  })

  it('답장이 409 면 답하는 중이라고 알린다', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(plan())
      .mockResolvedValueOnce(sse({ type: 'end' }))
      .mockResolvedValueOnce(new Response('{}', { status: 409 }))
    const { result } = renderHook(() => useChat())
    await act(() => result.current.start(SEED, null))
    await act(() => result.current.send('또'))
    expect(result.current.replies[0]?.error).toBe('타비도리가 아직 답하는 중이에요')
  })
})
