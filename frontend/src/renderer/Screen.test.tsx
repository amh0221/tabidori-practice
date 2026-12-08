import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Registry } from './SurfaceView'
import Screen from './Screen'

const CAT = 'https://example.test/catalog.json'
const ids = (v: unknown) => (Array.isArray(v) ? v.map(String) : [])
const registry: Registry = {
  Column: ({ props, child }) => <div>{ids(props.children).map(child)}</div>,
  Text: ({ props }) => <p>{String(props.text)}</p>,
  Button: ({ fire }) => (
    <button type="button" onClick={() => fire('onPress', { value: '고른 값' })}>
      누르기
    </button>
  ),
}
const msg = (components: object[]) => [
  { version: '1.0', createSurface: { surfaceId: 's', catalogId: CAT, components } },
]

describe('화면 그리기', () => {
  afterEach(cleanup)

  it('순환이 있으면 같은 부품을 반복해 그리지 않고 화면째 대체한다', () => {
    const onProblems = vi.fn()
    render(
      <Screen
        catalogId={CAT}
        registry={registry}
        onAction={() => {}}
        onProblems={onProblems}
        messages={msg([
          { id: 'root', component: 'Column', children: ['n', 'loop'] },
          { id: 'n', component: 'Text', text: '한 번만' },
          { id: 'loop', component: 'Column', children: ['root'] },
        ])}
      />,
    )
    expect(screen.queryByText('한 번만')).toBeNull()
    expect(screen.getByText('이 화면은 보여 드릴 수 없어요')).toBeTruthy()
    expect(onProblems.mock.calls[0]?.[0].some((m: string) => m.startsWith('순환'))).toBe(true)
  })

  it('모르는 부품은 그 자리만 대체하고 나머지는 그린다', () => {
    render(
      <Screen
        catalogId={CAT}
        registry={registry}
        onAction={() => {}}
        messages={msg([
          { id: 'root', component: 'Column', children: ['n', 'x'] },
          { id: 'n', component: 'Text', text: '보인다' },
          { id: 'x', component: 'Banner' },
        ])}
      />,
    )
    expect(screen.getByText('보인다')).toBeTruthy()
    expect(screen.getByText('이 부분은 보여 드릴 수 없어요')).toBeTruthy()
  })

  it('누르면 이벤트에 context 와 부품이 고른 값이 함께 간다', () => {
    const onAction = vi.fn()
    render(
      <Screen
        catalogId={CAT}
        registry={registry}
        onAction={onAction}
        messages={msg([
          {
            id: 'root',
            component: 'Button',
            onPress: { event: { name: 'pick', context: { spotId: 'tofukuji' } } },
          },
        ])}
      />,
    )
    screen.getByText('누르기').click()
    expect(onAction).toHaveBeenCalledWith({
      name: 'pick',
      context: { spotId: 'tofukuji', value: '고른 값' },
      sourceComponentId: 'root',
    })
  })

  it('메시지가 더 오면 다시 적용한다 — 데이터가 나중에 와도 바인딩이 풀린다', () => {
    const first = msg([{ id: 'root', component: 'Text', text: { '@path': '/greet' } }])
    const { rerender } = render(
      <Screen catalogId={CAT} registry={registry} onAction={() => {}} messages={first} />,
    )
    rerender(
      <Screen
        catalogId={CAT}
        registry={registry}
        onAction={() => {}}
        messages={[
          ...first,
          { version: '1.0', updateDataModel: { surfaceId: 's', path: '/greet', value: '안녕' } },
        ]}
      />,
    )
    expect(screen.getByText('안녕')).toBeTruthy()
  })
})
