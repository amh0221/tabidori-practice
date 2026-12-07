import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { factsFor, OUTPUTS, SPOTS, withData } from './samples'
import Screen from '../renderer/Screen'
import { registry } from './registry'
import { CATALOG_ID } from './types'

// 실제 Claude 출력(contracts/fixtures/genui)을 그대로 그려 본다. 서버 쪽 계약 테스트와 같은 파일이다
type Comp = { id: string; component: string; reason?: string }
type Msg = { createSurface?: { components?: Comp[] }; updateComponents?: { components?: Comp[] } }

// 끊어 받은 출력은 같은 부품이 여러 번 온다 — 부품마다 마지막 것만 본다
const reasons = (messages: unknown[]) => {
  const last = new Map<string, Comp>()
  for (const m of messages as Msg[])
    for (const c of m.createSurface?.components ?? m.updateComponents?.components ?? [])
      last.set(c.id, c)
  return [...last.values()]
    .filter((c) => c.component === 'SpotCard' && typeof c.reason === 'string')
    .map((c) => c.reason!)
}

// 실측 때 Claude 가 문법을 틀려 일부가 빠진 출력은 갤러리에서만 본다
const COMPLETE = Object.entries(OUTPUTS).filter(([, o]) => !o.measure?.problems.length)

describe('실제 Claude 출력', () => {
  afterEach(cleanup)

  it('견본이 있다', () => {
    expect(Object.keys(OUTPUTS).length).toBeGreaterThanOrEqual(7)
  })

  it.each(COMPLETE)('%s — 문제 없이 그려지고 추천 이유가 다 보인다', (_, o) => {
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
