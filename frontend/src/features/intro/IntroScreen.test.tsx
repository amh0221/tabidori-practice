import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import { StrictMode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

// 구글 지도 대신 가짜 3D 지도 요소. 몇 번 만들어졌는지 센다
vi.mock('@googlemaps/js-api-loader', () => {
  class FakeMap3D extends HTMLElement {
    static created = 0
    fov = 45
    constructor() {
      super()
      FakeMap3D.created++
    }
    flyCameraTo() {}
    stopCameraAnimation() {}
  }
  customElements.define('fake-map-3d', FakeMap3D)
  return {
    setOptions: () => {},
    importLibrary: async () => ({ Map3DElement: FakeMap3D }),
  }
})

describe('시작 화면의 3D 지도', () => {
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
    expect(container.querySelector('.map-host fake-map-3d')).not.toBeNull()
    const Fake = customElements.get('fake-map-3d') as unknown as { created: number }
    expect(Fake.created).toBe(1)
    expect(JSON.parse(localStorage.getItem('tabidori.map3dLoads') ?? '{}').n).toBe(1)
  })

  it('키 인증이 실패하면 구글 오류 창째 지도를 숨기고 우리 안내를 띄운다', async () => {
    vi.stubEnv('VITE_GOOGLE_MAPS_BROWSER_KEY', 'test-key')
    const { default: IntroScreen } = await import('./IntroScreen')
    const { container } = render(<IntroScreen />)
    await waitFor(() => expect(container.querySelector('.map-host fake-map-3d')).not.toBeNull())
    // 구글은 지도 생성을 성공으로 끝낸 뒤 이 전역 함수로만 실패를 알린다
    act(() => window.gm_authFailure?.())
    expect(container.querySelector('.map-host')).toHaveProperty('hidden', true)
    expect(screen.getByText(/지도를 불러오지 못해/)).toBeTruthy()
  })
})
