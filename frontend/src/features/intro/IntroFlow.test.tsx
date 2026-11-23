import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ReadLineResponse } from '../../api/client'
import IntroScreen from './IntroScreen'
import { FILL_MS, LAUNCH_TOTAL_MS } from './timeline'

// 백엔드(Claude) 대신 가짜 응답. 실제 API는 부르지 않는다
const readLine = vi.fn<(line: string) => Promise<ReadLineResponse>>()
vi.mock('../../api/client', () => ({ api: { readLine: (l: string) => readLine(l) } }))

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
  })
  afterEach(() => {
    cleanup()
    vi.useRealTimers()
  })

  // 타이머를 돌리면서 그 사이 끝난 응답(Promise)도 반영한다
  const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
  const lineInput = () => screen.getByLabelText('한 줄로 적기')
  const submit = () => fireEvent.submit(screen.getByRole('form', { name: '여행 일정표' }))

  it('한 줄만 쓰고 Enter: 받아 적은 뒤 날려서 교토에 내려앉는다', async () => {
    render(<IntroScreen />)
    fireEvent.change(lineInput(), { target: { value: '돌아오는 일요일 교토' } })
    submit()
    await advance(0)
    expect(readLine).toHaveBeenCalledWith('돌아오는 일요일 교토')
    expect(screen.getByLabelText(/어디로 떠나요/)).toHaveProperty('value', '교토')
    expect(screen.getByLabelText(/언제 떠나요/)).toHaveProperty('value', '11월 29일 일요일')
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.getByText(/교토에 내려앉았어요/)).toBeTruthy()
  })

  it('서버가 비운 칸은 질문 옆에 이유가 보인다', async () => {
    readLine.mockResolvedValue({
      ...KYOTO,
      area: null,
      notes: [{ field: 'area', message: "'삿포로'는 아직 준비 중이에요" }],
    })
    render(<IntroScreen />)
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    await advance(0)
    expect(screen.getByLabelText(/어디로 떠나요/)).toHaveProperty('value', '')
    expect(screen.getByText(/삿포로.*준비 중/)).toBeTruthy()
  })

  it('Enter 했는데 비운 칸이 있으면 멈춘다 — 고치고 다시 날리면 그 지역에 내려앉는다', async () => {
    readLine.mockResolvedValue({
      ...KYOTO,
      area: null,
      notes: [{ field: 'area', message: "'삿포로'는 아직 준비 중이에요" }],
    })
    render(<IntroScreen />)
    fireEvent.change(lineInput(), { target: { value: '삿포로 내일' } })
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.queryByText(/내려앉았어요/)).toBeNull()
    expect(lineInput()).toHaveProperty('disabled', false)

    // 칸을 고치면 그 칸의 이유는 사라진다
    fireEvent.change(screen.getByLabelText(/어디로 떠나요/), { target: { value: '오사카' } })
    expect(screen.queryByText(/준비 중/)).toBeNull()

    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).toHaveBeenCalledTimes(1)
    expect(screen.getByText(/오사카에 내려앉았어요/)).toBeTruthy()
  })

  it('서버가 오사카로 읽으면 오사카에 내려앉는다', async () => {
    readLine.mockResolvedValue({ ...KYOTO, area: '오사카' })
    render(<IntroScreen />)
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.getByText(/오사카에 내려앉았어요/)).toBeTruthy()
  })

  it('목록에 없는 지역을 직접 쓰면 기본 지역(교토)에 내려앉는다', async () => {
    render(<IntroScreen />)
    fireEvent.change(screen.getByLabelText(/어디로 떠나요/), { target: { value: '도쿄' } })
    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(screen.getByText(/교토에 내려앉았어요/)).toBeTruthy()
  })

  it('받아 적기가 실패하면 날리지 않고 직접 쓰라고 안내한다', async () => {
    readLine.mockRejectedValue(new Error('502'))
    render(<IntroScreen />)
    fireEvent.change(lineInput(), { target: { value: '교토' } })
    submit()
    await advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.getByText(/칸에 직접 써 주세요/)).toBeTruthy()
    expect(screen.queryByText(/내려앉았어요/)).toBeNull()
    expect(lineInput()).toHaveProperty('disabled', false)
  })

  it('칸에 직접 써 둔 게 있으면 받아 적기 없이 그대로 날린다', async () => {
    render(<IntroScreen />)
    fireEvent.change(screen.getByLabelText(/어디로 떠나요/), { target: { value: '오사카' } })
    submit()
    await advance(LAUNCH_TOTAL_MS)
    expect(readLine).not.toHaveBeenCalled()
    expect(screen.getByText(/오사카에 내려앉았어요/)).toBeTruthy()
  })

  it('건너뛰기: 바로 마지막 장면으로 간다', async () => {
    render(<IntroScreen />)
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    await advance(0)
    fireEvent.click(screen.getByRole('button', { name: '접어서 날리기' }))
    await advance(500)
    fireEvent.click(screen.getByRole('button', { name: '건너뛰기' }))
    expect(screen.getByText(/내려앉았어요/)).toBeTruthy()
  })

  it('처음부터: 종이를 다시 쓸 수 있게 된다', async () => {
    render(<IntroScreen />)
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
