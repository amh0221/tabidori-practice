import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import IntroScreen from './IntroScreen'
import { FILL_MS, LAUNCH_TOTAL_MS } from './timeline'

// 지도 키 없이 재생한다 — 연출 흐름만 본다 (지도는 IntroScreen.test.tsx)
describe('시작 연출 흐름', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    cleanup()
    vi.useRealTimers()
  })

  const advance = (ms: number) => act(() => vi.advanceTimersByTime(ms))

  it('한 줄만 쓰고 Enter: 칸을 먼저 채운 뒤 날려서 교토에 내려앉는다', () => {
    render(<IntroScreen />)
    const line = screen.getByLabelText('한 줄로 적기')
    fireEvent.change(line, { target: { value: '교토 당일치기' } })
    fireEvent.submit(screen.getByRole('form', { name: '여행 일정표' }))
    expect(screen.getByLabelText('어디로 떠나요?')).toHaveProperty('value', '교토 · 당일치기')
    advance(FILL_MS + LAUNCH_TOTAL_MS)
    expect(screen.getByText(/교토에 내려앉았어요/)).toBeTruthy()
  })

  it('건너뛰기: 바로 마지막 장면으로 간다', () => {
    render(<IntroScreen />)
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    fireEvent.click(screen.getByRole('button', { name: '접어서 날리기' }))
    advance(500)
    fireEvent.click(screen.getByRole('button', { name: '건너뛰기' }))
    expect(screen.getByText(/내려앉았어요/)).toBeTruthy()
  })

  it('처음부터: 종이를 다시 쓸 수 있게 된다', () => {
    render(<IntroScreen />)
    fireEvent.click(screen.getByRole('button', { name: '적어 줘' }))
    fireEvent.click(screen.getByRole('button', { name: '접어서 날리기' }))
    advance(1) // 접기는 0ms 타이머로 시작한다
    expect(screen.getByLabelText('한 줄로 적기')).toHaveProperty('disabled', true)
    advance(LAUNCH_TOTAL_MS)
    fireEvent.click(screen.getByRole('button', { name: '처음부터' }))
    expect(screen.getByLabelText('한 줄로 적기')).toHaveProperty('disabled', false)
  })
})
