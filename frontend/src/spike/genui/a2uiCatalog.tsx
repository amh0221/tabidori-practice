// A안 — A2UI v1.0 카탈로그. 이름 · 칸은 spike/genui/catalog_a2ui.py(파이썬, Claude 쪽)와 같아야 한다.
// 실제로 고르면 이 Zod 정의를 손으로 쓰지 않고 파이썬 카탈로그 JSON 에서 Catalog.fromJson 으로 읽는다
import { createComponentImplementation, useA2uiSurface, useSignalValue } from '@a2ui/react'
import { ColumnApi, RowApi } from '@a2ui/web_core/catalogs/basic/v1'
import { Catalog, CommonSchemas } from '@a2ui/web_core/v1_0'
import { z } from 'zod'
import type { Facts, SpotInfo } from './data'
import { ChoiceChipsView, DateAskView, MapFocusView, NoteView, SpotCardView } from './PaperParts'

export const CATALOG_ID = 'https://tabidori.dev/catalogs/paper/v1.json'

const NoteApi = {
  name: 'Note',
  schema: z.object({
    text: CommonSchemas.DynamicString,
    tone: z.enum(['info', 'caution']).optional(),
  }),
}
const SpotCardApi = {
  name: 'SpotCard',
  schema: z.object({
    spotId: z.string(),
    reason: CommonSchemas.DynamicString,
    onAdd: CommonSchemas.Action.optional(),
  }),
}
const ChoiceChipsApi = {
  name: 'ChoiceChips',
  schema: z.object({
    question: CommonSchemas.DynamicString,
    options: z.array(z.string()),
    onChoose: CommonSchemas.Action,
  }),
}
const DateAskApi = {
  name: 'DateAsk',
  schema: z.object({ question: CommonSchemas.DynamicString, onPick: CommonSchemas.Action }),
}
const MapFocusApi = { name: 'MapFocus', schema: z.object({ spotId: z.string() }) }

// 스팟 정보 · 사실은 서버가 데이터 모델(/spots, /facts)에 넣는다 — Claude 는 id 만 쓴다
function useSpot(spotId: string): SpotInfo | undefined {
  const surface = useA2uiSurface()
  return useSignalValue(surface!.dataModel.getSignal<SpotInfo>(`/spots/${spotId}`))
}
function useFacts(): Facts {
  const surface = useA2uiSurface()
  return (
    useSignalValue(surface!.dataModel.getSignal<Facts>('/facts')) ?? {
      closed: [],
      weather: null,
    }
  )
}

// 고르면 무엇이 일어나는지는 이벤트 이름으로만 안다 — 스파이크는 화면 아래 기록에 남긴다
let report: (line: string) => void = () => {}
export function onSpikeEvent(fn: (line: string) => void) {
  report = fn
}

const Note = createComponentImplementation(NoteApi, ({ props }) => (
  <NoteView text={props.text ?? ''} tone={props.tone} />
))

const SpotCard = createComponentImplementation(SpotCardApi, ({ props }) => {
  const spot = useSpot(props.spotId)
  const facts = useFacts()
  return (
    <SpotCardView
      spot={spot}
      spotId={props.spotId}
      reason={props.reason ?? ''}
      closed={facts.closed.includes(props.spotId)}
      rain={facts.weather === 'rain'}
      onAdd={props.onAdd ? () => props.onAdd?.() : undefined}
    />
  )
})

const ChoiceChips = createComponentImplementation(ChoiceChipsApi, ({ props }) => (
  <ChoiceChipsView
    question={props.question ?? ''}
    options={props.options}
    onChoose={(v) => {
      report(`선택: ${v}`)
      props.onChoose()
    }}
  />
))

const DateAsk = createComponentImplementation(DateAskApi, ({ props }) => (
  <DateAskView
    question={props.question ?? ''}
    onPick={(iso) => {
      report(`날짜: ${iso}`)
      props.onPick()
    }}
  />
))

const MapFocus = createComponentImplementation(MapFocusApi, ({ props }) => (
  <MapFocusView spot={useSpot(props.spotId)} />
))

// 배치 부품도 우리 모양으로 — 기본 카탈로그의 Row/Column 은 자체 스타일(웹 컴포넌트)이다
const Row = createComponentImplementation(RowApi, ({ props, buildChild }) => (
  <div className="gp-row">
    {(props.children as unknown as string[]).map((id) => buildChild(id))}
  </div>
))
const Column = createComponentImplementation(ColumnApi, ({ props, buildChild }) => (
  <div className="gp-col">
    {(props.children as unknown as string[]).map((id) => buildChild(id))}
  </div>
))

export const paperCatalog = new Catalog(CATALOG_ID, '1.0', [
  Row,
  Column,
  Note,
  SpotCard,
  ChoiceChips,
  DateAsk,
  MapFocus,
])
