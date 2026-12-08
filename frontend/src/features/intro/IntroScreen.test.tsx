import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import { StrictMode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

// 구글 지도 대신 가짜 지도. 몇 번 만들어졌는지 센다.
// 기본은 2D 벡터 지도(maps 라이브러리) — 3D 요소는 ?map= 으로 고를 때만 쓴다
vi.mock('@googlemaps/js-api-loader', () => {
  class FakeMap2D {
    static created = 0
    constructor(div: HTMLElement) {
      FakeMap2D.created++
      div.dataset.fake = 'map-2d'
    }
    moveCamera() {}
    getCenter() {
      return undefined
    }
    getZoom() {
      return undefined
    }
    getTilt() {
      return undefined
    }
    getHeading() {
      return undefined
    }
  }
  return {
    setOptions: () => {},
    importLibrary: async () => ({ Map: FakeMap2D, RenderingType: { VECTOR: 'VECTOR' } }),
    FakeMap2D,
  }
})

async function fakeCreated(): Promise<number> {
  const mod = (await import('@googlemaps/js-api-loader')) as unknown as {
    FakeMap2D: { created: number }
  }
  return mod.FakeMap2D.created
}

describe('시작 화면의 지도', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllEnvs()
    vi.resetModules()
    localStorage.clear()
  })

  it('StrictMode(개발 모드)에서도 지도는 한 번만 만들고, 화면에 붙어 있다', async () => {
    vi.stubEnv('VITE_GOOGLE_MAPS_BROWSER_KEY', 'test-key')
    const { default: IntroScreen } = await import('./IntroScreen')
    const { container } = render(
      <StrictMode>
        <IntroScreen />
      </StrictMode>,
    )
    await waitFor(() => expect(container.querySelector('.map-host')?.textContent).toBe(''))
    await new Promise((r) => setTimeout(r, 50)) // 모든 후속 처리가 끝난 뒤에도
    expect(container.querySelector('.map-host [data-fake="map-2d"]')).not.toBeNull()
    expect(await fakeCreated()).toBe(1)
    expect(JSON.parse(localStorage.getItem('tabidori.mapLoads') ?? '{}').n).toBe(1)
  })

  it('키 인증이 실패하면 구글 오류 창째 지도를 숨기고 우리 안내를 띄운다', async () => {
    vi.stubEnv('VITE_GOOGLE_MAPS_BROWSER_KEY', 'test-key')
    const { default: IntroScreen } = await import('./IntroScreen')
    const { container } = render(<IntroScreen />)
    await waitFor(() =>
      expect(container.querySelector('.map-host [data-fake="map-2d"]')).not.toBeNull(),
    )
    // 구글은 지도 생성을 성공으로 끝낸 뒤 이 전역 함수로만 실패를 알린다
    act(() => window.gm_authFailure?.())
    expect(container.querySelector('.map-host')).toHaveProperty('hidden', true)
    expect(screen.getByText(/지도를 불러오지 못해/)).toBeTruthy()
  })
})
