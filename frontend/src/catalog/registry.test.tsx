import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SPOTS, sample } from './samples'
import Screen from '../renderer/Screen'
import { MapFocusContext } from './MapFocus/context'
import { registry } from './registry'
import { CATALOG_ID } from './types'

const openapi = Object.values(
  import.meta.glob<{
    components: { schemas: { UiComponent: { discriminator: { mapping: Record<string, string> } } } }
  }>('../api/generated/openapi.json', { eager: true, import: 'default' }),
)[0]!

const draw = (messages: unknown[], onAction = vi.fn()) => {
  render(
    <Screen messages={messages} registry={registry} catalogId={CATALOG_ID} onAction={onAction} />,
  )
  return onAction
}

describe('카탈로그 부품', () => {
  afterEach(cleanup)

  it('등록표의 부품 이름 = 서버 카탈로그의 부품 이름', () => {
    const server = Object.keys(openapi.components.schemas.UiComponent.discriminator.mapping)
    expect(Object.keys(registry).sort()).toEqual(server.sort())
  })

  it('한마디: 스티커는 목록에 있는 것만 붙는다', () => {
    draw(
      sample([
        { id: 'a', component: 'Note', text: '붙는다', sticker: 'maple' },
        { id: 'b', component: 'Note', text: '안 붙는다', sticker: 'unicorn' },
      ]),
    )
    expect(screen.getByText('붙는다').querySelector('img')).toBeTruthy()
    expect(screen.getByText('안 붙는다').querySelector('img')).toBeNull()
  })

  it('스팟 카드: 이름은 서버 데이터에서, 휴무 · 비는 사실에서', () => {
    draw(
      sample(
        [
          { id: 'a', component: 'SpotCard', spotId: 'ippodo', reason: '말차' },
          { id: 'b', component: 'SpotCard', spotId: 'nanzenji', reason: '단풍' },
        ],
        { closures: { ippodo: 'red' }, weather: 'rain' },
      ),
    )
    expect(screen.getByText('잇포도 차호')).toBeTruthy()
    expect(screen.getByText('⚠ 이날 휴무')).toBeTruthy()
    // 잇포도는 실내라 ☂ 가 없고, 난젠지만 붙는다
    expect(screen.getAllByText('☂ 실외')).toHaveLength(1)
  })

  it('스팟 카드: 타비도리가 찾은 곳에만 「AI 추천」', () => {
    const found = { name: '산넨자카', nameJa: '三年坂', indoor: false, aiPick: true }
    draw(
      sample(
        [
          { id: 'a', component: 'SpotCard', spotId: 'sannen', reason: '골목' },
          { id: 'b', component: 'SpotCard', spotId: 'nanzenji', reason: '단풍' },
        ],
        {},
        { ...SPOTS, sannen: found },
      ),
    )
    // 견본의 큐레이션 스팟(난젠지)에는 붙지 않는다
    expect(screen.getAllByText('AI 추천')).toHaveLength(1)
    expect(screen.getByText('산넨자카').parentElement?.textContent).toContain('AI 추천')
  })

  it('스팟 카드: [담기]를 누르면 Claude 가 적은 이벤트가 간다', () => {
    const onAction = draw(
      sample([
        {
          id: 'c',
          component: 'SpotCard',
          spotId: 'tofukuji',
          reason: '단풍',
          onAdd: { event: { name: 'add_spot', context: { spotId: 'tofukuji' } } },
        },
      ]),
    )
    screen.getByText('담기').click()
    expect(onAction).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'add_spot', context: { spotId: 'tofukuji' } }),
    )
  })

  it('칩: 고른 값이 이벤트에 붙는다', () => {
    const onAction = draw(
      sample([
        {
          id: 'q',
          component: 'ChoiceChips',
          question: '언제?',
          options: ['오전', '오후'],
          onChoose: { event: { name: 'pick_time' } },
        },
      ]),
    )
    screen.getByText('오후').click()
    expect(onAction).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'pick_time', context: { value: '오후' } }),
    )
  })

  it('안내: 문장은 사실로 만들고, 사실이 없으면 그리지 않는다', () => {
    draw(
      sample(
        [
          { id: 'x', component: 'ClosureNotice', spotId: 'ippodo' },
          { id: 'y', component: 'ClosureNotice', spotId: 'tofukuji' },
          { id: 'w', component: 'WeatherNotice' },
        ],
        { closures: { ippodo: 'orange', tofukuji: 'green' } },
      ),
    )
    expect(screen.getByText('⚠ 잇포도 차호 — 이날 일부만 열어요')).toBeTruthy()
    // green(예외 없음) · 날씨 없음 → 안내가 하나뿐
    expect(screen.getAllByRole('note')).toHaveLength(1)
  })

  it('지도 초점: 그리지 않고 지도 쪽에 스팟 id 만 알린다', () => {
    const focus = vi.fn()
    const { container } = render(
      <MapFocusContext.Provider value={focus}>
        <Screen
          messages={sample([{ id: 'f', component: 'MapFocus', spotId: 'eikando' }])}
          registry={registry}
          catalogId={CATALOG_ID}
          onAction={() => {}}
        />
      </MapFocusContext.Provider>,
    )
    expect(focus).toHaveBeenCalledWith('eikando')
    expect(container.textContent).toBe('')
  })
})
