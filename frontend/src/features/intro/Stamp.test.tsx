import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { pickStamp } from './pickStamp'
import Stamp, { STAMP_KINDS } from './Stamp'

describe('우표 · 소인', () => {
  afterEach(cleanup)

  it('지역을 고르기 전에는 빈 우표 자리만, 고르면 우표가 붙는다', () => {
    const { container, rerender } = render(
      <Stamp kind={0} area={null} affixed={false} postmarked={false} />,
    )
    expect(container.querySelector('.stamp-slot')).not.toBeNull()
    expect(container.querySelector('.stamp-paper')).toBeNull()
    rerender(<Stamp kind={0} area="교토" affixed postmarked={false} />)
    expect(container.querySelector('.stamp-paper')).not.toBeNull()
    expect(container.querySelector('.stamp-postmark')).toBeNull()
  })

  it('부치면 소인에 지역이 찍힌다', () => {
    const { container } = render(<Stamp kind={0} area="오사카" affixed postmarked hit />)
    expect(container.querySelector('.stamp-postmark')?.textContent).toMatch(/^오사카\d{2}\.\d{2}$/)
    expect(container.querySelector('.stamp-postmark.is-hit')).not.toBeNull()
  })

  it('우표 그림은 일본풍 여러 장 중 하나 — 뽑은 번호대로 그린다', () => {
    expect(STAMP_KINDS).toBe(15)
    for (let i = 0; i < 50; i++) {
      const k = pickStamp()
      expect(Number.isInteger(k) && k >= 0 && k < STAMP_KINDS).toBe(true)
    }
    const { container } = render(<Stamp kind={3} area="교토" affixed postmarked={false} />)
    expect(container.querySelector('.stamp-paper')?.getAttribute('data-kind')).toBe('3')
  })

  it('꾸밈이라 화면 읽기에는 숨긴다', () => {
    const { container } = render(<Stamp kind={0} area="교토" affixed postmarked />)
    expect(container.firstElementChild?.getAttribute('aria-hidden')).toBe('true')
  })
})
