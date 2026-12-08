import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

describe('App', () => {
  afterEach(() => vi.restoreAllMocks())

  it('백엔드가 응답하면 "정상"을 보여준다', async () => {
    // 시작 화면도 지역 목록을 부르므로 주소마다 응답을 따로 만든다(Response 본문은 한 번만 읽힌다)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const body = String(input).endsWith('/api/areas') ? [] : { status: 'ok', service: 'backend' }
      return new Response(JSON.stringify(body), { status: 200 })
    })
    render(<App />)
    expect(await screen.findByText(/정상/)).toBeTruthy()
  })
})
