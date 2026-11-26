import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import SpikePage from './SpikePage'

// 스파이크가 두 방식 모두 같은 부품을 그리는지만 본다(결정 후 폴더째 지운다)
describe('생성형 UI 스파이크', () => {
  afterEach(cleanup)
  it('세 방식이 같은 입력에서 스팟 카드 · 날짜 질문을 그린다', async () => {
    render(<SpikePage />)
    fireEvent.click(screen.getByRole('button', { name: '교토 · 단풍 · 날짜 없음' }))
    fireEvent.click(screen.getByRole('button', { name: '손 예시' }))
    expect((await screen.findAllByText('도후쿠지')).length).toBeGreaterThanOrEqual(3)
    expect(screen.getAllByText('언제 가세요?').length).toBe(3)
    expect(screen.getAllByText(/종이새 → 도후쿠지/).length).toBe(3)
  })
})
