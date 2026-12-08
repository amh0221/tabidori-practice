import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useTray } from './useTray'

const item = (place_id: string, position: number) => ({
  place_id,
  name: place_id,
  name_ja: null,
  position,
  is_curated: false,
  dwell_min: null,
  mode_to_next: null,
  closure: null,
})
const tray = (version: number, ...ids: string[]) => ({
  plan_id: 'p1',
  tray_version: version,
  items: ids.map((id, i) => item(id, i + 1)),
})
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const planWith = (t: ReturnType<typeof tray>) =>
  json({ plan_id: 'p1', stage: 'editing', filters: {}, tray: t, last_verify: null })

describe('트레이', () => {
  afterEach(() => vi.restoreAllMocks())

  const open = async (...more: Response[]) => {
    const fetch = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(planWith(tray(0)))
    for (const r of more) fetch.mockResolvedValueOnce(r)
    const hook = renderHook(() => useTray('p1'))
    await act(async () => {})
    return { fetch, hook }
  }

  it('담으면 서버가 준 트레이로 그리고, 날아갈 곳을 알린다', async () => {
    const { fetch, hook } = await open(json(tray(1, 'a'), 201))
    await act(() => hook.result.current.add('a', null))
    expect(hook.result.current.items.map((i) => i.place_id)).toEqual(['a'])
    expect(hook.result.current.has('a')).toBe(true)
    expect(hook.result.current.landed).toEqual({ placeId: 'a', from: null, look: null })
    const [url, init] = fetch.mock.calls[1]!
    expect(String(url)).toMatch(/\/api\/plans\/p1\/tray$/)
    expect(init?.body).toBe(JSON.stringify({ place_id: 'a' }))
    expect(init?.credentials).toBe('include')
  })

  it('이미 담은 곳 · 가득 참은 안내만 하고 트레이는 그대로', async () => {
    const { hook } = await open(json({}, 409), json({}, 400))
    await act(() => hook.result.current.add('a', null))
    expect(hook.result.current.notice).toBe('이미 담은 곳이에요')
    await act(() => hook.result.current.add('b', null))
    expect(hook.result.current.notice).toBe('10곳까지 담을 수 있어요')
    expect(hook.result.current.items).toEqual([])
  })

  it('7곳째에 권장 수를 한 번 알린다', async () => {
    const six = ['a', 'b', 'c', 'd', 'e', 'f']
    const { hook } = await open(
      json(tray(7, ...six, 'g'), 201),
      json(tray(8, ...six, 'g', 'h'), 201),
    )
    await act(() => hook.result.current.add('g', null))
    expect(hook.result.current.notice).toMatch(/6곳이 넘으면/)
    await act(() => hook.result.current.add('h', null))
    expect(hook.result.current.notice).toBeNull()
  })

  it('순서는 버전과 함께 보내고, 그 사이 바뀌었으면(409) 최신 트레이로 다시 그린다', async () => {
    const { fetch, hook } = await open(
      json(tray(2, 'a', 'b'), 201),
      json({}, 409),
      planWith(tray(5, 'b', 'a', 'c')),
    )
    await act(() => hook.result.current.add('b', null))
    await act(() => hook.result.current.move('b', 0))
    const [, init] = fetch.mock.calls[2]!
    expect(init?.method).toBe('PUT')
    expect(init?.body).toBe(JSON.stringify({ place_ids: ['b', 'a'], tray_version: 2 }))
    expect(hook.result.current.items.map((i) => i.place_id)).toEqual(['b', 'a', 'c'])
    expect(hook.result.current.notice).toMatch(/최신으로/)
  })
})
