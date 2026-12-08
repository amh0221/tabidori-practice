// 설계: notes/generative-ui.md
// 카탈로그 등록표 — 부품 이름(UiComponent 의 component)마다 그리는 함수 하나. 빠지면 타입 검사가 멈춘다.
// 에이전트가 보낸 props 는 타입을 믿지 않고 여기서 좁힌다(계약은 서버가 먼저 검사한다)
import type { PartRenderer } from '../renderer/SurfaceView'
import ChoiceChips from './ChoiceChips/ChoiceChips'
import DateAsk from './DateAsk/DateAsk'
import { closureOf, factsOf, spotOf } from './facts'
import { Column, Row } from './Layout/Layout'
import MapFocus from './MapFocus/MapFocus'
import Note from './Note/Note'
import { ClosureNotice, WeatherNotice } from './Notices/Notices'
import Placed from './SpotCard/Placed'
import SpotCard from './SpotCard/SpotCard'
import { isSticker } from './stickers'
import type { PartName } from './types'
import './parts.css'

const str = (v: unknown) => (typeof v === 'string' ? v : '')
const strs = (v: unknown) =>
  Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []

export const registry: Record<PartName, PartRenderer> = {
  Column: ({ props, child }) => <Column>{strs(props.children).map(child)}</Column>,
  Row: ({ props, child }) => <Row>{strs(props.children).map(child)}</Row>,
  Note: ({ props }) => (
    <Note
      text={str(props.text)}
      tone={props.tone === 'caution' ? 'caution' : 'info'}
      sticker={isSticker(props.sticker) ? props.sticker : null}
    />
  ),
  SpotCard: ({ props, raw, fire, data }) => {
    const id = str(props.spotId)
    const facts = factsOf(data)
    const spot = spotOf(data, id)
    // 착지 화면에서는 지도의 그 핀 옆에 놓인다 — 자리는 화면 쪽이 정한다(placement.ts)
    return (
      <Placed spotId={id} spot={spot}>
        <SpotCard
          spotId={id}
          spot={spot}
          reason={str(props.reason)}
          closure={closureOf(facts, id)}
          rain={facts.weather === 'rain'}
          onAdd={raw.onAdd ? () => fire('onAdd') : undefined}
        />
      </Placed>
    )
  },
  ChoiceChips: ({ props, fire }) => (
    <ChoiceChips
      question={str(props.question)}
      options={strs(props.options)}
      onChoose={(value) => fire('onChoose', { value })}
    />
  ),
  DateAsk: ({ props, fire }) => (
    <DateAsk question={str(props.question)} onPick={(date) => fire('onPick', { date })} />
  ),
  MapFocus: ({ props }) => <MapFocus spotId={str(props.spotId)} />,
  ClosureNotice: ({ props, data }) => {
    const id = str(props.spotId)
    return <ClosureNotice spot={spotOf(data, id)} closure={closureOf(factsOf(data), id)} />
  },
  WeatherNotice: ({ data }) => <WeatherNotice rain={factsOf(data).weather === 'rain'} />,
}
