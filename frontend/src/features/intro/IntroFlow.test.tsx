import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Area, ReadLineResponse } from '../../api/client'
import IntroScreen from './IntroScreen'
import { FILL_MS, LAUNCH_TOTAL_MS } from './timeline'

// 백엔드(Claude) 대신 가짜 응답. 실제 API는 부르지 않는다
const readLine = vi.fn<(line: string) => Promise<ReadLineResponse>>()
const areas = vi.fn<() => Promise<Area[]>>()
// 첫 화면 스트림은 끝나지 않는 것으로 둔다 — 여기서는 연출 흐름만 본다(받기는 Landing.test.tsx)
const startChat = vi.fn((_id: string, _body: unknown) => new Promise<never>(() => {}))
const createPlan = vi.fn((_body: unknown) => Promise.resolve({ plan_id: 'p1' }))
vi.mock('../../api/client', () => ({
  api: {
    readLine: (l: string) => readLine(l),
    areas: () => areas(),
    createPlan: (body: unknown) => createPlan(body),
    // 트레이는 Landing · useTray 시험이 본다 — 여기서는 답하지 않는 것으로
    plan: () => new Promise<never>(() => {}),
    startChat: (id: string, body: unknown) => startChat(id, body),
  },
  ApiError: class extends Error {},
}))

const AREAS: Area[] = [
  { area_id: 1, name: '오사카', lat: 34.6873, lng: 135.5259 },
  { area_id: 2, name: '교토', lat: 35.0035, lng: 135.768 },
]

const KYOTO: ReadLineResponse = {
  area: '교토',
  date: '2026-11-29',
  modes: ['walk', 'transit'],
  wish: '단풍이랑 말차',
  notes: [],
}

// 지도 키 없이 재생한다 — 연출 흐름만 본다 (지도는 IntroScreen.test.tsx)
describe('시작 연출 흐름', () => {
  // 달력 모듈을 처음 불러오는 데 실제 시간이 걸린다(가짜 타이머로는 못 당긴다) — 미리 한 번 불러 둔다
  beforeAll(async () => {
    await import('../../ui/date/DateSlip')
    await import('./BirdOverlay') // 종이새도 lazy — 착지 뒤 선회가 끝나야 패널이 열린다
  })
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2026, 10, 23)) // 응답 날짜(2026-11-29)와 같은 해 — 연도가 붙지 않는다
    readLine.mockReset().mockResolvedValue(KYOTO)
    startChat.mockClear()
    createPlan.mockClear()
    areas.mockReset().mockResolvedValue(AREAS)
  })
  afterEach(() => {
    cleanup()
    vi.useRealTimers()
  })

  // 타이머를 돌리면서 그 사이 끝난 응답(Promise)도 반영한다
  const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
  const lineInput = () => screen.getByLabelText('한 줄로 적기')
  const submit = () => fireEvent.submit(screen.getByRole('form', { name: '여행 일정표' }))
  const area = (name: string) => screen.getByRole('radio', { name })
  // 착지하면 대화 패널이 펼쳐지고, 조건 칩에 지역이 붙는다
  const landedAt = (name: string) => {
    expect(screen.getByRole('complementary', { name: '타비도리 어드바이저' })).toBeTruthy()
    return within(screen.getByRole('list', { name: '여행 조건' })).getByText(name)
  }
  const notLanded = () => screen.queryByRole('complementary', { name: '타비도리 어드바이저' })
  const dateButton = () => screen.getByRole('button', { name: /언제 떠나요/ })
  const open = async () => {
    render(<IntroScreen />)
    await advance(0) // 지역 목록
  }
  // 달력 내용은 처음 열 때 따로 불러온다(DateSlip lazy)
  const openCalendar = async () => {
    fireEvent.click(dateButton())
    for (let i = 0; i < 5 && !screen.queryByRole('grid'); i++) await advance(0)
    return screen.getByRole('dialog', { name: '떠나는 날 고르기' })
  }

  it('한 줄만 쓰고 Enter: 받아 적은 뒤 날려서 교토에 내려앉는다', async () => {
    await open()
    fireEvent.change(lineInput(), { target: { value: '돌아오는 일요일 교토' } })
    submit()
    await advance(0)
    expect(readLine).toHaveBeenCalledWith('돌아오는 일요일 교토')
    expect(area('교토')).toHaveProperty('checked', true)
    expect(dateButton().textContent).toBe('11월 29일 일요일')
    // 날리는 순간 일정을 만들고 첫 화면을 받기 시작한다 — 연출 동안 부품을 모아 둔다
    expect(createPlan).toHaveBeenCalledWith({
      area_id: 2,
      date: '2026-11-29',
      allowed_modes: ['walk', 'transit'],
    })
    expect(startChat).toHaveBeenCalledWith('p1', { wish: '단풍이랑 말차' })
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(landedAt('교토')).toBeTruthy()
  })

  it('지역 칩은 서버 목록이다', async () => {
    await open()
    expect(screen.getAllByRole('radio').map((r) => r.getAttribute('value'))).toEqual([
      '오사카',
      '교토',
    ])
  })

  it('서버가 비운 칸은 질문 옆에 이유가 보인다', async () => {
    readLine.mockResolvedValue({
      ...KYOTO,
      area: null,
      notes: [{ field: 'area', message: "'삿포로'는 아직 준비 중이에요" }],
    })
    await open()
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    await advance(0)
    expect(area('교토')).toHaveProperty('checked', false)
    expect(screen.getByText(/삿포로.*준비 중/)).toBeTruthy()
  })

  it('Enter 했는데 비운 칸이 있으면 멈춘다 — 고르고 다시 날리면 그 지역에 내려앉는다', async () => {
    readLine.mockResolvedValue({
      ...KYOTO,
      area: null,
      notes: [{ field: 'area', message: "'삿포로'는 아직 준비 중이에요" }],
    })
    await open()
    fireEvent.change(lineInput(), { target: { value: '삿포로 내일' } })
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(notLanded()).toBeNull()

    // 칸을 고르면 그 칸의 이유는 사라진다
    fireEvent.click(area('오사카'))
    expect(screen.queryByText(/준비 중/)).toBeNull()

    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).toHaveBeenCalledTimes(1)
    expect(landedAt('오사카')).toBeTruthy()
  })

  it('받아 적었는데 지역을 말하지 않았으면 멈추고 지역 칩으로 초점을 옮긴다', async () => {
    readLine.mockResolvedValue({ ...KYOTO, area: null })
    await open()
    fireEvent.change(lineInput(), { target: { value: '내일 단풍' } })
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(notLanded()).toBeNull()
    expect(screen.getByText('어디로 갈지 골라 주세요')).toBeTruthy()
    expect(document.activeElement).toBe(area('오사카'))
  })

  it('지역만 고르면 받아 적기 없이 날린다 — 날짜는 없어도 된다', async () => {
    await open()
    fireEvent.click(area('오사카'))
    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).not.toHaveBeenCalled()
    expect(landedAt('오사카')).toBeTruthy()
  })

  it('지역 없이 날리면 출발하지 않고 이유를 보여 준다', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: '도보' }))
    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).not.toHaveBeenCalled()
    expect(notLanded()).toBeNull()
    expect(screen.getByText('어디로 갈지 골라 주세요')).toBeTruthy()
  })

  it('달력: 지난 날은 못 고르고, 고르면 칸에 적히고 버튼으로 초점이 돌아온다', async () => {
    await open()
    expect(dateButton().textContent).toBe('날짜 고르기')
    const slip = await openCalendar()
    // 다가오는 일요일(11/29)이 있는 달이 열린다
    expect(slip.textContent).toContain('11월')
    expect(screen.getByRole('button', { name: /11월 22일/ })).toHaveProperty('disabled', true)

    fireEvent.click(screen.getByRole('button', { name: /11월 30일/ }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(dateButton().textContent).toBe('11월 30일 월요일')
    expect(document.activeElement).toBe(dateButton())

    fireEvent.click(screen.getByRole('button', { name: '지우기' }))
    expect(dateButton().textContent).toBe('날짜 고르기')
  })

  it('달력: Esc 로 닫는다', async () => {
    await open()
    await openCalendar()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(dateButton())
  })

  it('달력: 쪽지 밖으로 나가는 Tab 은 닫고 날짜 버튼으로 돌아온다 — 페이지 밖으로 새지 않게', async () => {
    await open()
    const slip = await openCalendar()
    const stops = slip.querySelectorAll<HTMLElement>('button:not([disabled]), [tabindex="0"]')

    // 쪽지 안의 이동은 막지 않는다
    stops[0]!.focus()
    fireEvent.keyDown(stops[0]!, { key: 'Tab' })
    expect(screen.queryByRole('dialog')).toBeTruthy()

    const last = stops[stops.length - 1]!
    last.focus()
    fireEvent.keyDown(last, { key: 'Tab' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(dateButton())

    const again = await openCalendar()
    const first = again.querySelectorAll<HTMLElement>('button:not([disabled]), [tabindex="0"]')[0]!
    first.focus()
    fireEvent.keyDown(first, { key: 'Tab', shiftKey: true })
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('달력이 열린 채로 받아 적기가 시작되면 닫는다', async () => {
    await open()
    await openCalendar()
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('지역 목록을 못 불러오면 한 줄로 적으라고 안내한다', async () => {
    areas.mockRejectedValue(new Error('500'))
    await open()
    expect(screen.queryAllByRole('radio')).toHaveLength(0)
    expect(screen.getByText(/지역 목록을 불러오지 못했어요/)).toBeTruthy()
  })

  it('받아 적기가 실패하면 날리지 않고 직접 고르라고 안내한다', async () => {
    readLine.mockRejectedValue(new Error('502'))
    await open()
    fireEvent.change(lineInput(), { target: { value: '교토' } })
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.getByText(/칸에서 직접 골라 주세요/)).toBeTruthy()
    expect(notLanded()).toBeNull()
    expect(lineInput()).toHaveProperty('disabled', false)
  })

  it('건너뛰기: 바로 마지막 장면으로 간다', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    await advance(0)
    fireEvent.click(screen.getByRole('button', { name: '접어서 날리기' }))
    await advance(500)
    fireEvent.click(screen.getByRole('button', { name: '건너뛰기' }))
    expect(notLanded()).not.toBeNull()
  })

  it('처음부터: 종이를 다시 쓸 수 있게 된다', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    await advance(0)
    fireEvent.click(screen.getByRole('button', { name: '접어서 날리기' }))
    await advance(1) // 접기는 0ms 타이머로 시작한다
    expect(lineInput()).toHaveProperty('disabled', true)
    await advance(LAUNCH_TOTAL_MS)
    fireEvent.click(screen.getByRole('button', { name: '처음부터' }))
    expect(lineInput()).toHaveProperty('disabled', false)
  })
})
