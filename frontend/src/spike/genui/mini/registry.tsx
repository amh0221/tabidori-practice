// C안 — 우리 카탈로그의 등록표. 이름 · 칸은 spike/genui/catalog_a2ui.py(Claude 쪽 Pydantic)와 같다
import type { Facts, SpotInfo } from '../data'
import { ChoiceChipsView, DateAskView, MapFocusView, NoteView, SpotCardView } from '../PaperParts'
import type { Registry } from './MiniSurface'
import { getPath } from './surface'

const str = (v: unknown) => (typeof v === 'string' ? v : '')
const ids = (v: unknown) =>
  Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []

export const paperRegistry: Registry = {
  Column: ({ props, child }) => <div className="gp-col">{ids(props.children).map(child)}</div>,
  Row: ({ props, child }) => <div className="gp-row">{ids(props.children).map(child)}</div>,
  Note: ({ props }) => (
    <NoteView text={str(props.text)} tone={props.tone === 'caution' ? 'caution' : 'info'} />
  ),
  // 스팟 정보 · 사실은 서버가 데이터 모델(/spots, /facts)에 넣는다 — Claude 는 id 만 쓴다
  SpotCard: ({ props, raw, fire, data }) => {
    const id = str(props.spotId)
    const facts = (getPath(data, '/facts') as Facts | undefined) ?? { closed: [], weather: null }
    return (
      <SpotCardView
        spot={getPath(data, `/spots/${id}`) as SpotInfo | undefined}
        spotId={id}
        reason={str(props.reason)}
        closed={facts.closed.includes(id)}
        rain={facts.weather === 'rain'}
        onAdd={raw.onAdd ? () => fire('onAdd') : undefined}
      />
    )
  },
  ChoiceChips: ({ props, fire }) => (
    <ChoiceChipsView
      question={str(props.question)}
      options={ids(props.options)}
      onChoose={(value) => fire('onChoose', { value })}
    />
  ),
  DateAsk: ({ props, fire }) => (
    <DateAskView question={str(props.question)} onPick={(date) => fire('onPick', { date })} />
  ),
  MapFocus: ({ props, data }) => (
    <MapFocusView spot={getPath(data, `/spots/${str(props.spotId)}`) as SpotInfo | undefined} />
  ),
}
