import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Area, ReadLineResponse } from '../../api/client'
import IntroScreen from './IntroScreen'
import { FILL_MS, LAUNCH_TOTAL_MS } from './timeline'

// 백엔드(Claude) 대신 가짜 응답. 실제 API는 부르지 않는다
const readLine = vi.fn<(line: string) => Promise<ReadLineResponse>>()
const areas = vi.fn<() => Promise<Area[]>>()
vi.mock('../../api/client', () => ({
  api: { readLine: (l: string) => readLine(l), areas: () => areas() },
}))

const AREAS: Area[] = [
  { name: '오사카', lat: 34.6873, lng: 135.5259 },
  { name: '교토', lat: 35.0035, lng: 135.768 },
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
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2026, 10, 23)) // 응답 날짜(2026-11-29)와 같은 해 — 연도가 붙지 않는다
    readLine.mockReset().mockResolvedValue(KYOTO)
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
  const dateButton = () => screen.getByRole('button', { name: /언제 떠나요/ })
  const open = async () => {
    render(<IntroScreen />)
    await advance(0) // 지역 목록
  }

  it('한 줄만 쓰고 Enter: 받아 적은 뒤 날려서 교토에 내려앉는다', async () => {
    await open()
    fireEvent.change(lineInput(), { target: { value: '돌아오는 일요일 교토' } })
    submit()
    await advance(0)
    expect(readLine).toHaveBeenCalledWith('돌아오는 일요일 교토')
    expect(area('교토')).toHaveProperty('checked', true)
    expect(dateButton().textContent).toBe('11월 29일 일요일')
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.getByText(/교토에 내려앉았어요/)).toBeTruthy()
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
    expect(screen.queryByText(/내려앉았어요/)).toBeNull()

    // 칸을 고르면 그 칸의 이유는 사라진다
    fireEvent.click(area('오사카'))
    expect(screen.queryByText(/준비 중/)).toBeNull()

    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).toHaveBeenCalledTimes(1)
    expect(screen.getByText(/오사카에 내려앉았어요/)).toBeTruthy()
  })

  it('받아 적었는데 지역을 말하지 않았으면 멈추고 지역 칩으로 초점을 옮긴다', async () => {
    readLine.mockResolvedValue({ ...KYOTO, area: null })
    await open()
    fireEvent.change(lineInput(), { target: { value: '내일 단풍' } })
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.queryByText(/내려앉았어요/)).toBeNull()
    expect(screen.getByText('어디로 갈지 골라 주세요')).toBeTruthy()
    expect(document.activeElement).toBe(area('오사카'))
  })

  it('지역만 고르면 받아 적기 없이 날린다 — 날짜는 없어도 된다', async () => {
    await open()
    fireEvent.click(area('오사카'))
    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).not.toHaveBeenCalled()
    expect(screen.getByText(/오사카에 내려앉았어요/)).toBeTruthy()
  })

  it('지역 없이 날리면 출발하지 않고 이유를 보여 준다', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: '도보' }))
    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).not.toHaveBeenCalled()
    expect(screen.queryByText(/내려앉았어요/)).toBeNull()
    expect(screen.getByText('어디로 갈지 골라 주세요')).toBeTruthy()
  })

  it('달력: 지난 날은 못 고르고, 고르면 칸에 적히고 버튼으로 초점이 돌아온다', async () => {
    await open()
    expect(dateButton().textContent).toBe('날짜 고르기')
    fireEvent.click(dateButton())
    const slip = screen.getByRole('dialog', { name: '떠나는 날 고르기' })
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
    fireEvent.click(dateButton())
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(dateButton())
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
    expect(screen.queryByText(/내려앉았어요/)).toBeNull()
    expect(lineInput()).toHaveProperty('disabled', false)
  })

  it('건너뛰기: 바로 마지막 장면으로 간다', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    await advance(0)
    fireEvent.click(screen.getByRole('button', { name: '접어서 날리기' }))
    await advance(500)
    fireEvent.click(screen.getByRole('button', { name: '건너뛰기' }))
    expect(screen.getByText(/내려앉았어요/)).toBeTruthy()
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
