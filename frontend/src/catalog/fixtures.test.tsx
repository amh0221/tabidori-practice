import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { factsFor, OUTPUTS, SPOTS, withData } from './samples'
import Screen from '../renderer/Screen'
import { registry } from './registry'
import { CATALOG_ID } from './types'

// 실제 Claude 출력(contracts/fixtures/genui)을 그대로 그려 본다. 서버 쪽 계약 테스트와 같은 파일이다
const reasons = (messages: unknown[]) =>
  messages.flatMap((m) =>
    (
      (m as { createSurface?: { components?: { component: string; reason?: string }[] } })
        .createSurface?.components ?? []
    )
      .filter((c) => c.component === 'SpotCard' && typeof c.reason === 'string')
      .map((c) => c.reason!),
  )

describe('실제 Claude 출력', () => {
  afterEach(cleanup)

  it('견본이 있다', () => {
    expect(Object.keys(OUTPUTS).length).toBeGreaterThanOrEqual(7)
  })

  it.each(Object.entries(OUTPUTS))('%s — 문제 없이 그려지고 추천 이유가 다 보인다', (_, o) => {
    const onProblems = vi.fn()
    render(
      <Screen
        messages={withData(o.messages, { spots: SPOTS, facts: factsFor(o.scenario) })}
        registry={registry}
        catalogId={CATALOG_ID}
        onAction={() => {}}
        onProblems={onProblems}
      />,
    )
    expect(onProblems).not.toHaveBeenCalled()
    for (const r of reasons(o.messages)) expect(screen.getByText(r)).toBeTruthy()
  })
})
