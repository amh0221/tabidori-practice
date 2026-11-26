import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import MiniScreen, { CATALOG_ID } from './MiniScreen'

const facts = { closed: [], weather: null }
const msg = (components: object[]) => [
  { version: '1.0', createSurface: { surfaceId: 's', catalogId: CATALOG_ID, components } },
]

describe('작은 렌더러 화면', () => {
  afterEach(cleanup)

  it('순환이 있으면 같은 부품을 반복해 그리지 않고 화면째 대체한다', () => {
    render(
      <MiniScreen
        facts={facts}
        onEvent={() => {}}
        messages={msg([
          { id: 'root', component: 'Column', children: ['n', 'loop'] },
          { id: 'n', component: 'Note', text: '한 번만' },
          { id: 'loop', component: 'Column', children: ['root'] },
        ])}
      />,
    )
    expect(screen.queryByText('한 번만')).toBeNull()
    expect(screen.getByText('이 화면은 보여 드릴 수 없어요')).toBeTruthy()
  })

  it('모르는 부품은 그 자리만 대체하고 나머지는 그린다', () => {
    render(
      <MiniScreen
        facts={facts}
        onEvent={() => {}}
        messages={msg([
          { id: 'root', component: 'Column', children: ['n', 'x'] },
          { id: 'n', component: 'Note', text: '보인다' },
          { id: 'x', component: 'Banner' },
        ])}
      />,
    )
    expect(screen.getByText('보인다')).toBeTruthy()
    expect(screen.getByText('이 부분은 보여 드릴 수 없어요')).toBeTruthy()
  })
})
