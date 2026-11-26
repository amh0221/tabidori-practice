import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import A2uiScreen from '../A2uiScreen'
import { FACTS_BY_SCENARIO } from '../data'
import MiniScreen from './MiniScreen'

// 실제 Claude 출력(spike/genui/results → fixtures)을 공식 렌더러와 작은 렌더러로 각각 그려 글자를 비교한다
const files = import.meta.glob<{
  approach: string
  scenario: string
  run: number
  messages?: unknown[]
}>('../fixtures/a2ui-*.json', { eager: true, import: 'default' })

const text = (el: HTMLElement) => (el.textContent ?? '').replace(/\s+/g, ' ').trim()

describe('C안 작은 렌더러 = 공식 렌더러', () => {
  afterEach(cleanup)
  const cases = Object.entries(files).filter(([, r]) => r.messages)
  it.each(cases)('%s', async (_, r) => {
    const facts = FACTS_BY_SCENARIO[r.scenario] ?? { closed: [], weather: null }
    const a = render(<A2uiScreen messages={r.messages!} facts={facts} onEvent={() => {}} />)
    await new Promise((ok) => setTimeout(ok, 0)) // 공식 렌더러는 첫 렌더 뒤에 내용을 채운다
    const official = text(a.container)
    a.unmount()
    const c = render(<MiniScreen messages={r.messages!} facts={facts} onEvent={() => {}} />)
    expect(text(c.container)).toBe(official)
    expect(official.length).toBeGreaterThan(20)
  })
})
