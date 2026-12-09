import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CATALOG_ID } from '../../catalog/types'
import type { MapView } from '../../map/loader'
import type { FirstView, Reply } from '../../stream/useChat'
import Landing from './Landing'
import type { Itinerary } from './oneLine'
import type { Tray as TrayState } from './useTray'

const TRIP: Itinerary = { area: '교토', date: null, modes: ['walk', 'transit'], wish: '단풍' }

const EIKANDO = { name: '에이칸도', nameJa: '永観堂', indoor: false, lat: 35.0145, lng: 135.7943 }
const NANZENJI = { name: '난젠지', nameJa: '南禅寺', indoor: false, lat: 35.0113, lng: 135.7942 }

/** 안내 한 줄 + 스팟 카드들. 데이터는 서버가 넣는 모양 그대로(좌표 포함) */
function screenOf(spots: Record<string, object>): unknown[] {
  const ids = Object.keys(spots)
  return [
    {
      version: '1.0',
      createSurface: {
        surfaceId: 'main',
        catalogId: CATALOG_ID,
        components: [
          { id: 'root', component: 'Column', children: ['note', ...ids.map((i) => `card-${i}`)] },
          { id: 'note', component: 'Note', text: '단풍 보기 좋은 곳이에요' },
          ...ids.map((i) => ({
            id: `card-${i}`,
            component: 'SpotCard',
            spotId: i,
            reason: '단풍',
          })),
        ],
      },
    },
    {
      version: '1.0',
      updateDataModel: { surfaceId: 'main', path: '/', value: { spots, facts: {} } },
    },
  ]
}
const MESSAGES = screenOf({ eikando: EIKANDO })

const view = (v: Partial<FirstView>): FirstView => ({
  status: 'done',
  messages: MESSAGES,
  say: '',
  error: null,
  ...v,
})

/** 가짜 지도. 핀 자리는 문서에 붙인 div — 카드가 그 안에 그려지는지 본다 */
function fakeMap() {
  const slots: HTMLElement[] = []
  const map: MapView = {
    baseFov: 45,
    flyTo: () => {},
    jump: () => {},
    setFov: () => {},
    detach: () => {},
    pin: vi.fn(async () => {
      const el = document.createElement('div')
      document.body.append(el)
      slots.push(el)
      // 펼친 카드의 핀만 앞으로 — 실제로는 마커의 zIndex, 여기서는 표시로 확인한다
      return {
        el,
        remove: () => el.remove(),
        front: (on: boolean) => el.toggleAttribute('data-front', on),
      }
    }),
    fit: vi.fn(),
    setInteractive: vi.fn(),
    onIdle: vi.fn(() => () => {}),
    onMove: vi.fn(() => () => {}),
    // 시험 환경에는 화면 좌표가 없다 — 꼬리표를 보는 시험만 바꿔 끼운다
    toScreen: vi.fn(() => null),
  }
  return { map, slots }
}

const reply = (r: Partial<Reply>): Reply => ({
  me: '비 오면 어떡해?',
  status: 'done',
  messages: [],
  say: '',
  error: null,
  ...r,
})

// 트레이 — 담기 흐름은 아래 「담기」 묶음에서 바꿔 끼운다
const TRAY: TrayState = {
  items: [],
  landed: null,
  done: () => {},
  notice: null,
  has: () => false,
  add: vi.fn(async () => {}),
  remove: async () => {},
  move: async () => {},
}

const show = (p: {
  v?: Partial<FirstView>
  replies?: Reply[]
  onSend?: (text: string) => void
  map?: MapView | null
  onRetry?: () => void
  reduced?: boolean
  tray?: TrayState
}) =>
  render(
    <Landing
      trip={TRIP}
      stamp={0}
      view={view(p.v ?? {})}
      replies={p.replies ?? []}
      onSend={p.onSend ?? (() => {})}
      map={p.map ?? null}
      reduced={p.reduced ?? true}
      arrived
      onRetry={p.onRetry ?? (() => {})}
      onRestart={() => {}}
      tray={p.tray ?? TRAY}
    />,
  )

describe('착지 직후 장면', () => {
  afterEach(() => {
    cleanup()
    document.body.innerHTML = ''
  })

  it('조건 칩: 지역 · 날짜 · 이동수단', () => {
    show({})
    const tags = within(screen.getByRole('list', { name: '여행 조건' }))
    expect(tags.getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      '교토',
      '날짜 미정',
      '도보 · 전철',
    ])
  })

  it('대화는 처음에 적은 한 줄(내 말)로 시작하고, 타비도리 의 말이 이어진다', () => {
    show({})
    const items = within(screen.getByRole('list', { name: '대화' })).getAllByRole('listitem')
    expect(items[0]?.textContent).toBe('나: 단풍')
    expect(items[0]?.className).toContain('is-me')
    expect(items[1]?.className).toContain('is-bird')
    expect(within(items[1]!).getByText('단풍 보기 좋은 곳이에요')).toBeTruthy()
  })

  it('칸에서만 골랐으면(한 줄이 비면) 고른 조건을 첫 말로', () => {
    render(
      <Landing
        trip={{ ...TRIP, wish: ' ' }}
        stamp={0}
        view={view({})}
        replies={[]}
        onSend={() => {}}
        map={null}
        reduced
        arrived
        onRetry={() => {}}
        onRestart={() => {}}
        tray={TRAY}
      />,
    )
    const first = within(screen.getByRole('list', { name: '대화' })).getAllByRole('listitem')[0]
    expect(first?.textContent).toBe('나: 교토, 도보 · 전철')
  })

  it('칩을 누르면 그 글이 곧 답장이 된다 — 답하는 중에는 보내지 않는다', () => {
    const chips: unknown[] = [
      {
        version: '1.0',
        createSurface: {
          surfaceId: 'main',
          catalogId: CATALOG_ID,
          components: [
            { id: 'root', component: 'Column', children: ['ask'] },
            {
              id: 'ask',
              component: 'ChoiceChips',
              question: '어떤 하루가 끌려요?',
              options: ['단풍 산책', '전망 · 사진'],
              onChoose: { event: { name: 'choose_day' } },
            },
          ],
        },
      },
    ]
    const onSend = vi.fn()
    const { unmount } = show({ v: { messages: chips }, onSend })
    // 칩이 있으면 입력란이 「직접 적어도 된다」고 알린다
    expect(screen.getByRole('textbox', { name: '타비도리에게 답장' })).toHaveProperty(
      'placeholder',
      '골라도 되고, 직접 적어도 돼요',
    )
    fireEvent.click(screen.getByRole('button', { name: '전망 · 사진' }))
    expect(onSend).toHaveBeenCalledWith('전망 · 사진')
    unmount()

    const later = vi.fn()
    show({
      v: { messages: chips },
      replies: [reply({ status: 'streaming', messages: [] })],
      onSend: later,
    })
    fireEvent.click(screen.getByRole('button', { name: '단풍 산책' }))
    expect(later).not.toHaveBeenCalled()
  })

  it('답장을 보내면 onSend 로 넘기고 입력란을 비운다 — 빈 답장은 보내지 않는다', () => {
    const onSend = vi.fn()
    show({ onSend })
    const box = screen.getByRole('textbox', { name: '타비도리에게 답장' })
    const go = screen.getByRole('button', { name: '보내기' })
    fireEvent.click(go)
    expect(onSend).not.toHaveBeenCalled()
    fireEvent.change(box, { target: { value: '말차 디저트도 넣어 줘' } })
    fireEvent.click(go)
    expect(onSend).toHaveBeenCalledWith('말차 디저트도 넣어 줘')
    expect((box as HTMLInputElement).value).toBe('')
    // 질문이 없는 화면은 그냥 「답장 적기」
    expect(box).toHaveProperty('placeholder', '답장 적기')
  })

  it('타비도리가 답하는 동안은 입력을 잠그고 이유를 말한다', () => {
    show({ replies: [reply({ status: 'streaming' })] })
    expect(screen.getByRole('textbox', { name: '타비도리에게 답장' })).toHaveProperty(
      'disabled',
      true,
    )
    expect(screen.getByRole('button', { name: '보내기' })).toHaveProperty('disabled', true)
    expect(screen.getByText('타비도리가 답을 쓰는 중이에요')).toBeTruthy()
    expect(screen.getByText('답장을 쓰는 중이에요')).toBeTruthy()
  })

  it('이름은 한글로 적고, 답이 끝날 때까지 말풍선 끝에 점을 둔다', () => {
    show({
      replies: [
        reply({ status: 'streaming' }),
        reply({ say: '실내도 볼까요?', status: 'streaming' }),
      ],
    })
    const birds = document.querySelectorAll('.msg.is-bird')
    expect(within(birds[1] as HTMLElement).getByText('타비도리')).toBeTruthy()
    expect(screen.getByRole('heading', { name: '타비도리 어드바이저' })).toBeTruthy()
    // 아직 말이 없으면 글 + 점. 점은 꾸밈 — 읽는 글은 "쓰는 중이에요" 그대로
    expect(screen.getByRole('status').textContent).toBe('답장을 쓰는 중이에요')
    // 말이 나온 뒤에는 점만 말풍선 끝에. 끝난 차례(첫 화면)에는 없다
    expect(birds[0]?.querySelector('.wait-dots')).toBeNull()
    expect(birds[2]?.querySelector('.wait-dots.is-trailing')).not.toBeNull()
  })

  it('답장이 화면을 다시 짜면 말풍선은 쌓이고 부품은 새 것으로 갈아 끼운다', () => {
    const rain = screenOf({ nanzenji: NANZENJI })
    show({ replies: [reply({ say: '실내도 볼까요?', messages: rain })] })
    const items = within(screen.getByRole('list', { name: '대화' })).getAllByRole('listitem')
    expect(items.map((li) => li.className.includes('is-me'))).toEqual([true, false, true, false])
    expect(items[2]?.textContent).toBe('나: 비 오면 어떡해?')
    expect(within(items[3]!).getByText('실내도 볼까요?')).toBeTruthy()
    // 부품 자리는 하나 — 첫 화면의 에이칸도는 사라지고 난젠지가 마지막 말풍선에
    expect(screen.queryByText('에이칸도')).toBeNull()
    expect(within(items[3]!).getByText('난젠지')).toBeTruthy()
    // 지나간 화면의 한마디는 글로 남는다
    expect(within(items[1]!).getByText('단풍 보기 좋은 곳이에요')).toBeTruthy()
  })

  it('말로만 답하면 지금 화면이 그대로 남는다', () => {
    show({ replies: [reply({ say: '좋아요, 그대로 가요' })] })
    const items = within(screen.getByRole('list', { name: '대화' })).getAllByRole('listitem')
    expect(within(items[1]!).getByText('에이칸도')).toBeTruthy()
    expect(within(items[3]!).getByText('좋아요, 그대로 가요')).toBeTruthy()
  })

  it('답장이 실패하면 그 말풍선에 이유를 보이고 다시 보낼 수 있다', () => {
    show({ replies: [reply({ status: 'error', error: '답장을 받지 못했어요' })] })
    expect(screen.getByRole('alert').textContent).toContain('답장을 받지 못했어요')
    expect(screen.queryByRole('button', { name: '다시 시도' })).toBeNull()
    expect(screen.getByRole('textbox', { name: '타비도리에게 답장' })).toHaveProperty(
      'disabled',
      false,
    )
  })

  it('지도에서도 이전 카드를 떼고 새 화면의 카드를 꽂는다', async () => {
    const { map, slots } = fakeMap()
    const { rerender } = show({ map })
    await act(async () => {})
    expect(slots[0]?.textContent).toContain('에이칸도')
    rerender(
      <Landing
        trip={TRIP}
        stamp={0}
        view={view({})}
        replies={[reply({ messages: screenOf({ nanzenji: NANZENJI }) })]}
        onSend={() => {}}
        map={map}
        reduced
        arrived
        onRetry={() => {}}
        onRestart={() => {}}
        tray={TRAY}
      />,
    )
    await act(async () => {})
    await act(async () => {})
    expect(slots[0]?.isConnected).toBe(false)
    expect(map.pin).toHaveBeenLastCalledWith({ lat: 35.0113, lng: 135.7942 })
    expect(slots.at(-1)?.textContent).toContain('난젠지')
  })

  it('지도가 없으면 스팟 카드도 대화 패널 안에 놓인다', () => {
    show({})
    const panel = within(screen.getByRole('complementary', { name: '타비도리 어드바이저' }))
    expect(panel.getByText('단풍 보기 좋은 곳이에요')).toBeTruthy()
    expect(panel.getByText('에이칸도')).toBeTruthy()
  })

  it('지도가 있으면 스팟 카드는 그 핀 자리에 놓이고, 카메라가 핀을 맞춘다', async () => {
    const { map, slots } = fakeMap()
    show({ map })
    await act(async () => {})
    expect(map.pin).toHaveBeenCalledWith({ lat: 35.0145, lng: 135.7943 })
    expect(slots[0]?.textContent).toContain('에이칸도')
    expect(slots[0]?.querySelector('.spot-pin-dot')).not.toBeNull()
    const panel = within(screen.getByRole('complementary', { name: '타비도리 어드바이저' }))
    expect(panel.queryByText('에이칸도')).toBeNull()
    expect(panel.getByText('단풍 보기 좋은 곳이에요')).toBeTruthy()
    expect(map.fit).toHaveBeenCalledWith([{ lat: 35.0145, lng: 135.7943 }], expect.any(Object))
  })

  it('지도 위 카드는 한 번에 하나만 펼친다 — 나머지는 이름 꼬리표, 누르면 그 카드가 펼쳐진다', async () => {
    const { map, slots } = fakeMap()
    const two = screenOf({ eikando: EIKANDO, nanzenji: NANZENJI })
    show({ v: { messages: two }, map })
    await act(async () => {})
    // 처음 꽂힌 핀(에이칸도)이 펼쳐지고, 난젠지는 꼬리표만
    expect(slots[0]?.querySelector('.part-card')).not.toBeNull()
    const label = within(slots[1]!).getByRole('button', { name: '난젠지' })
    expect(slots[1]?.querySelector('.part-card')).toBeNull()
    expect(slots.map((s) => s.hasAttribute('data-front'))).toEqual([true, false])
    fireEvent.click(label)
    expect(slots[1]?.querySelector('.part-card')).not.toBeNull()
    expect(within(slots[0]!).getByRole('button', { name: '에이칸도' })).toBeTruthy()
    // 펼친 카드의 핀이 옆 핀의 꼬리표보다 위에 온다
    expect(slots.map((s) => s.hasAttribute('data-front'))).toEqual([false, true])
    // 점을 눌러도 펼쳐진다
    fireEvent.click(slots[0]!.querySelector('.spot-pin-dot')!)
    expect(slots[0]?.querySelector('.part-card')).not.toBeNull()
    expect(slots[1]?.querySelector('.part-card')).toBeNull()
    expect(map.fit).toHaveBeenLastCalledWith(
      [
        { lat: 35.0145, lng: 135.7943 },
        { lat: 35.0113, lng: 135.7942 },
      ],
      expect.any(Object),
    )
  })

  it('새가 메모를 떨어뜨리기 전까지 첫 카드는 숨겨 두고, 연출이 끝나지 않아도 결국 펼친다', async () => {
    // setTimeout 만 가짜로 — requestAnimationFrame 까지 바꾸면 뒤 시험의 핀 배치 계산이 멈춘다
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    try {
      const { map, slots } = fakeMap()
      show({ map, reduced: false })
      await act(async () => {})
      // 숨긴 카드도 문서에는 있다(visibility) — 보이지 않는 동안 누를 수 없을 뿐
      expect(slots[0]?.querySelector('.part-card')).not.toBeNull()
      expect(slots[0]?.classList.contains('is-pending')).toBe(true)
      await act(async () => {
        vi.advanceTimersByTime(5000)
      })
      expect(slots[0]?.classList.contains('is-pending')).toBe(false)
      expect(slots[0]?.classList.contains('is-delivered')).toBe(true)
      // 자라나는 연출은 한 번만 — 끝나면 클래스를 떼어 다시 열 때 또 자라나지 않게
      fireEvent.animationEnd(slots[0]!.querySelector('.part-card')!)
      expect(slots[0]?.classList.contains('is-delivered')).toBe(false)
    } finally {
      vi.useRealTimers()
    }
  })

  it('동작 줄이기면 새 없이 카드를 바로 펼친다', async () => {
    const { map, slots } = fakeMap()
    show({ map })
    await act(async () => {})
    expect(slots[0]?.classList.contains('is-pending')).toBe(false)
    expect(document.querySelector('.paper-bird')).toBeNull()
  })

  it('가까운 핀은 "이름 외 n곳"으로 묶이고 카드는 접힌다 — 누르면 그곳들이 보이게 확대', async () => {
    // 화면 위치: 꽂힌 순서대로 점을 놓는다. 에이칸도 · 난젠지는 꼬리표가 겹칠 만큼 가깝다
    const at = [
      { x: 500, y: 400 },
      { x: 505, y: 380 },
    ]
    const { map, slots } = fakeMap()
    const rect = vi
      .spyOn(HTMLElement.prototype, 'getBoundingClientRect')
      .mockImplementation(function (this: HTMLElement) {
        const i = slots.findIndex((s) => s.contains(this))
        const p = this.classList.contains('spot-pin-dot') ? at[i] : undefined
        return (
          p
            ? {
                left: p.x - 9,
                top: p.y - 9,
                right: p.x + 9,
                bottom: p.y + 9,
                width: 18,
                height: 18,
              }
            : { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 }
        ) as DOMRect
      })
    try {
      show({ v: { messages: screenOf({ eikando: EIKANDO, nanzenji: NANZENJI }) }, map })
      await act(async () => {})
      const tag = await waitFor(() =>
        within(slots[0]!).getByRole('button', { name: '에이칸도 외 1곳' }),
      )
      expect(slots[0]?.querySelector('.part-card')).toBeNull()
      expect(slots[1]?.classList.contains('is-merged')).toBe(true)
      fireEvent.click(tag)
      // 풀릴 만큼만 — 너무 가까이 들어가지 않게 최대 줌을 건다
      expect(map.fit).toHaveBeenLastCalledWith(
        [
          { lat: 35.0145, lng: 135.7943 },
          { lat: 35.0113, lng: 135.7942 },
        ],
        expect.any(Object),
        16,
      )
    } finally {
      rect.mockRestore()
    }
  })

  it('펼친 카드는 접을 수 있다 — 접은 동안은 아무 카드도 펼치지 않고, 꼬리표를 누르면 다시 펼친다', async () => {
    const { map, slots } = fakeMap()
    show({ map })
    await act(async () => {})
    fireEvent.click(within(slots[0]!).getByRole('button', { name: '에이칸도 접기' }))
    expect(slots[0]?.querySelector('.part-card')).toBeNull()
    fireEvent.click(within(slots[0]!).getByRole('button', { name: '에이칸도' }))
    expect(slots[0]?.querySelector('.part-card')).not.toBeNull()
  })

  it('화면 밖으로 나간 스팟은 가장자리 꼬리표로 — 누르면 그리로 가서 카드를 편다', async () => {
    const { map, slots } = fakeMap()
    // 에이칸도는 보이는 지도(패널 왼쪽) 오른쪽 밖, 난젠지는 안
    map.toScreen = vi.fn((at) =>
      at.lat === EIKANDO.lat ? { x: 2000, y: 400 } : { x: 300, y: 400 },
    )
    show({ v: { messages: screenOf({ eikando: EIKANDO, nanzenji: NANZENJI }) }, map })
    await act(async () => {})
    const tag = await screen.findByRole('button', { name: '에이칸도, 오른쪽' })
    expect(screen.queryByRole('button', { name: /난젠지, / })).toBeNull()
    fireEvent.click(within(slots[1]!).getByRole('button', { name: '난젠지' }))
    fireEvent.click(tag)
    expect(map.fit).toHaveBeenLastCalledWith(
      [{ lat: EIKANDO.lat, lng: EIKANDO.lng }],
      expect.any(Object),
      16,
    )
    expect(slots[0]?.querySelector('.part-card')).not.toBeNull()
    // 누른 꼬리표는 사라진다 — 포커스는 펼친 카드로(문서 맨 앞으로 튀지 않게)
    await waitFor(() =>
      expect(document.activeElement?.getAttribute('aria-label')).toBe('에이칸도 접기'),
    )
  })

  it('착지 뒤에는 지도를 손으로 움직일 수 있다', () => {
    const { map } = fakeMap()
    show({ map })
    expect(map.setInteractive).toHaveBeenCalledWith(true)
  })

  it('지도가 자리를 못 붙이면 카드는 패널에 남는다', async () => {
    const { map } = fakeMap()
    map.pin = vi.fn(async () => null)
    show({ map })
    await act(async () => {})
    const panel = within(screen.getByRole('complementary', { name: '타비도리 어드바이저' }))
    expect(panel.getByText('에이칸도')).toBeTruthy()
  })

  it('받는 중이고 아직 부품이 없으면 짜는 중이라고 알린다', () => {
    show({ v: { status: 'streaming', messages: [] } })
    expect(screen.getByRole('status').textContent).toBe('교토에 맞춰 화면을 짜는 중이에요')
  })

  it('실패하면 이유와 [다시 시도]', () => {
    const onRetry = vi.fn()
    show({ v: { status: 'error', messages: [], error: '연결이 끊겼어요' }, onRetry })
    const alert = within(screen.getByRole('alert'))
    expect(alert.getByText('연결이 끊겼어요')).toBeTruthy()
    fireEvent.click(alert.getByRole('button', { name: '다시 시도' }))
    expect(onRetry).toHaveBeenCalledOnce()
  })

  describe('담기', () => {
    it('Claude 가 이벤트를 안 붙여도 카드에 [담기]가 있고, 누르면 그 스팟을 트레이에 담는다', () => {
      const add = vi.fn(async () => {})
      show({ tray: { ...TRAY, add } })
      fireEvent.click(screen.getByRole('button', { name: '담기' }))
      expect(add).toHaveBeenCalledWith('eikando', expect.any(HTMLElement))
    })

    it('이미 담은 카드는 「담음 ✓」', () => {
      show({ tray: { ...TRAY, has: (id) => id === 'eikando' } })
      const done = screen.getByRole('button', { name: '담음 ✓' })
      expect(done).toHaveProperty('disabled', true)
      expect(screen.queryByRole('button', { name: '담기' })).toBeNull()
    })

    it('트레이가 비면 어디에 걸리는지 알려 준다', () => {
      show({})
      const tray = within(screen.getByRole('region', { name: '담은 곳' }))
      expect(tray.getByText('카드의 [담기]로 여기에 걸어 두세요')).toBeTruthy()
      expect(tray.getByText(/곳$/, { selector: '.tray-summary' }).textContent).toBe('교토 · 0곳')
      // 검증은 다음 단계 — 자리만 잡고, 날짜가 없으면 먼저 고르라고
      expect(tray.getByRole('button', { name: '검증하기' })).toHaveProperty('disabled', true)
      expect(tray.getByText('날짜를 먼저 선택해주세요')).toBeTruthy()
    })

    it('담은 곳은 순서대로 걸리고, 옮기기 · 빼기가 있다', () => {
      const move = vi.fn(async () => {})
      const remove = vi.fn(async () => {})
      const item = (place_id: string, name: string, position: number) => ({
        place_id,
        name,
        name_ja: name === '에이칸도' ? '永観堂' : null,
        position,
        is_curated: false,
        dwell_min: null,
        mode_to_next: null,
        closure: null,
      })
      show({
        tray: {
          ...TRAY,
          items: [item('a', '에이칸도', 1), item('b', '난젠지', 2)],
          move,
          remove,
          notice: '이미 담은 곳이에요',
        },
      })
      const tray = within(screen.getByRole('region', { name: '담은 곳' }))
      expect(
        tray.getAllByRole('listitem').map((li) => li.querySelector('.tray-name')?.textContent),
      ).toEqual(['1번째 에이칸도', '2번째 난젠지'])
      expect(tray.getByRole('button', { name: '에이칸도 앞으로' })).toHaveProperty('disabled', true)
      fireEvent.click(tray.getByRole('button', { name: '에이칸도 뒤로' }))
      expect(move).toHaveBeenCalledWith('a', 1)
      fireEvent.click(tray.getByRole('button', { name: '난젠지 빼기' }))
      expect(remove).toHaveBeenCalledWith('b')
      expect(tray.getByText('이미 담은 곳이에요').getAttribute('aria-live')).toBe('polite')
    })

    it('접으면 요약 · [검증하기]만 남고, 담으면 다시 펼친다', () => {
      show({})
      const tray = within(screen.getByRole('region', { name: '담은 곳' }))
      fireEvent.click(tray.getByRole('button', { name: '▾ 접기' }))
      const open = tray.getByRole('button', { name: '▴ 담은 곳 펼치기' })
      expect(open.getAttribute('aria-expanded')).toBe('false')
      expect(tray.getByText('카드의 [담기]로 여기에 걸어 두세요').closest('[hidden]')).toBeTruthy()
      expect(tray.getByRole('button', { name: '검증하기' })).toBeTruthy()
      fireEvent.click(screen.getByRole('button', { name: '담기' }))
      expect(tray.getByRole('button', { name: '▾ 접기' }).getAttribute('aria-expanded')).toBe(
        'true',
      )
    })
  })
})
