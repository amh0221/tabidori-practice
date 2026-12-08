import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import PartsGallery from './PartsGallery'

describe('부품 갤러리', () => {
  afterEach(cleanup)

  it('상태 견본 · 스티커 · 실제 출력이 한 화면에 그려지고, 문제는 이벤트 기록에만 남는다', () => {
    render(<PartsGallery />)
    expect(screen.getByRole('heading', { name: '상태별' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: '스티커' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: '실제 Claude 출력' })).toBeTruthy()
    // 없는 스팟 견본은 id 를 보이지 않는다
    expect(screen.queryByText(/nowhere/)).toBeNull()
    expect(screen.getByText('스팟 정보를 불러오지 못했어요')).toBeTruthy()
  })
})
