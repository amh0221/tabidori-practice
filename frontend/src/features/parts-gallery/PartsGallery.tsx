// 부품 갤러리 — 개발 서버에서만(?parts). 부품마다 상태별 견본과 실제 Claude 출력을 한 화면에 둔다.
// 견본도 진짜 렌더러(Screen)를 거친다 — 갤러리에서 보이는 것이 앱에서 보이는 것이다
import { useCallback, useState } from 'react'
import { MapFocusContext } from '../../catalog/MapFocus/context'
import { registry } from '../../catalog/registry'
import { STICKERS } from '../../catalog/stickers'
import { CATALOG_ID } from '../../catalog/types'
import Screen from '../../renderer/Screen'
import type { ActionEvent } from '../../renderer/surfaceState'
import { factsFor, OUTPUTS, sample, SPOTS, withData } from '../../catalog/samples'
import LiveFirstView from './LiveFirstView'
import './gallery.css'

const add = (spotId: string) => ({ event: { name: 'add_spot', context: { spotId } } })
const LONG_SPOTS = {
  ...SPOTS,
  long: {
    name: '기요미즈데라 오쿠노인 앞 전망대에서 내려다보는 산넨자카 골목길',
    nameJa: '清水寺奥の院前展望台',
    photoUrl: null,
    indoor: false,
    // 긴 이름 옆 「AI 추천」 배지 자리도 같이 본다
    aiPick: true,
  },
}

// 메시지는 모듈에서 한 번만 만든다 — 그릴 때마다 새 배열이면 화면이 매번 다시 적용된다
const REAL = Object.entries(OUTPUTS).map(([name, o]) => ({
  name,
  o,
  messages: withData(o.messages, { spots: SPOTS, facts: factsFor(o.scenario) }),
}))

const CASES: { part: string; label: string; messages: unknown[] }[] = [
  {
    part: 'Note',
    label: '평소',
    messages: sample([{ id: 'n', component: 'Note', text: '젖은 단풍은 색이 더 깊어 보여요.' }]),
  },
  {
    part: 'Note',
    label: '스티커',
    messages: sample([
      { id: 'n', component: 'Note', text: '단풍이랑 말차, 둘 다 챙겨 볼게요.', sticker: 'maple' },
    ]),
  },
  {
    part: 'Note',
    label: 'caution',
    messages: sample([
      { id: 'n', component: 'Note', text: '이 일정이면 이동이 꽤 길어요.', tone: 'caution' },
    ]),
  },
  {
    part: 'Note',
    label: '긴 글',
    messages: sample([
      {
        id: 'n',
        component: 'Note',
        text: '교토 단풍은 11월 하순이 절정이라 사람이 많아요. 아침 일찍 도후쿠지부터 보고, 점심 뒤에 난젠지 쪽으로 걸어가면 덜 붐벼요.',
        sticker: 'torii',
      },
    ]),
  },
  {
    part: 'SpotCard',
    label: '평소',
    messages: sample([
      {
        id: 'c',
        component: 'SpotCard',
        spotId: 'tofukuji',
        reason: '단풍 터널로 유명한 곳이에요',
        onAdd: add('tofukuji'),
      },
    ]),
  },
  {
    part: 'SpotCard',
    label: '이날 휴무',
    messages: sample(
      [
        {
          id: 'c',
          component: 'SpotCard',
          spotId: 'ippodo',
          reason: '말차를 원하셔서',
          onAdd: add('ippodo'),
        },
      ],
      { closures: { ippodo: 'red' } },
    ),
  },
  {
    part: 'SpotCard',
    label: '일부 휴무',
    messages: sample(
      [
        {
          id: 'c',
          component: 'SpotCard',
          spotId: 'museum',
          reason: '비 오는 날 실내로',
          onAdd: add('museum'),
        },
      ],
      { closures: { museum: 'orange' } },
    ),
  },
  {
    part: 'SpotCard',
    label: '비 · 실외 / 실내',
    messages: sample(
      [
        { id: 'r', component: 'Row', children: ['a', 'b'] },
        { id: 'a', component: 'SpotCard', spotId: 'nanzenji', reason: '산책하듯 걷기 좋아요' },
        { id: 'b', component: 'SpotCard', spotId: 'museum', reason: '비를 피해 실내로' },
      ],
      { weather: 'rain' },
    ),
  },
  {
    part: 'SpotCard',
    label: '긴 이름',
    messages: sample(
      [{ id: 'c', component: 'SpotCard', spotId: 'long', reason: '전망을 좋아하신다고 해서' }],
      {},
      LONG_SPOTS,
    ),
  },
  {
    part: 'SpotCard',
    label: '없는 스팟',
    messages: sample([{ id: 'c', component: 'SpotCard', spotId: 'nowhere', reason: '—' }]),
  },
  {
    part: 'ChoiceChips',
    label: '3개',
    messages: sample([
      {
        id: 'q',
        component: 'ChoiceChips',
        question: '단풍은 언제 걸을까요?',
        options: ['오전', '오후', '해 질 무렵'],
        onChoose: { event: { name: 'pick_time' } },
      },
    ]),
  },
  {
    part: 'ChoiceChips',
    label: '6개',
    messages: sample([
      {
        id: 'q',
        component: 'ChoiceChips',
        question: '무엇을 더 보고 싶어요?',
        options: ['절', '정원', '카페', '시장', '야경', '온천'],
        onChoose: { event: { name: 'pick_theme' } },
      },
    ]),
  },
  {
    part: 'DateAsk',
    label: '평소',
    messages: sample([
      {
        id: 'd',
        component: 'DateAsk',
        question: '날짜를 알려 주시면 휴무까지 확인할게요',
        onPick: { event: { name: 'pick_date' } },
      },
    ]),
  },
  {
    part: 'ClosureNotice',
    label: '전면 · 일부',
    messages: sample(
      [
        { id: 'x', component: 'ClosureNotice', spotId: 'ippodo' },
        { id: 'y', component: 'ClosureNotice', spotId: 'museum' },
      ],
      { closures: { ippodo: 'red', museum: 'orange' } },
    ),
  },
  {
    part: 'ClosureNotice',
    label: '휴무 없음(그리지 않음)',
    messages: sample([{ id: 'x', component: 'ClosureNotice', spotId: 'tofukuji' }]),
  },
  {
    part: 'WeatherNotice',
    label: '비',
    messages: sample([{ id: 'w', component: 'WeatherNotice' }], { weather: 'rain' }),
  },
  {
    part: 'WeatherNotice',
    label: '날씨 없음(그리지 않음)',
    messages: sample([{ id: 'w', component: 'WeatherNotice' }]),
  },
  {
    part: 'MapFocus',
    label: '그리지 않고 로그만',
    messages: sample([{ id: 'f', component: 'MapFocus', spotId: 'eikando' }]),
  },
]

export default function PartsGallery() {
  const [log, setLog] = useState<string[]>([])
  const push = useCallback((line: string) => setLog((l) => [line, ...l].slice(0, 30)), [])
  const onAction = useCallback(
    (e: ActionEvent) => push(`${e.name} ${JSON.stringify(e.context)}`),
    [push],
  )
  const onProblems = useCallback((ps: string[]) => ps.forEach((m) => push(`⚠ ${m}`)), [push])
  const focus = useCallback((id: string) => push(`🕊 종이새 → ${id}`), [push])

  return (
    <MapFocusContext.Provider value={focus}>
      <div className="gallery">
        <main>
          <h1>생성형 UI 부품</h1>
          <section>
            <h2>실시간 — 에이전트가 짠 첫 화면</h2>
            <LiveFirstView onAction={onAction} onProblems={onProblems} />
          </section>
          <section>
            <h2>상태별</h2>
            <div className="gallery-grid">
              {CASES.map((c) => (
                <figure key={`${c.part}-${c.label}`}>
                  <figcaption>
                    <b>{c.part}</b> {c.label}
                  </figcaption>
                  <Screen
                    messages={c.messages}
                    registry={registry}
                    catalogId={CATALOG_ID}
                    onAction={onAction}
                    onProblems={onProblems}
                  />
                </figure>
              ))}
            </div>
          </section>
          <section>
            <h2>스티커</h2>
            <ul className="gallery-stickers">
              {Object.entries(STICKERS).map(([name, s]) => (
                <li key={name}>
                  <img src={s.src} alt="" width={64} height={64} />
                  <span>
                    {s.label} <code>{name}</code>
                  </span>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2>실제 Claude 출력</h2>
            <div className="gallery-grid is-wide">
              {REAL.map(({ name, o, messages }) => (
                <figure key={name}>
                  <figcaption>
                    <b>{o.title}</b> {name} · {o.model}
                  </figcaption>
                  {o.say && <p className="gallery-say">{o.say}</p>}
                  <Screen
                    messages={messages}
                    registry={registry}
                    catalogId={CATALOG_ID}
                    onAction={onAction}
                    onProblems={onProblems}
                  />
                </figure>
              ))}
            </div>
          </section>
        </main>
        <aside aria-label="이벤트 기록">
          <h2>이벤트</h2>
          <ol>
            {log.map((l, i) => (
              <li key={`${i}-${l}`}>{l}</li>
            ))}
          </ol>
        </aside>
      </div>
    </MapFocusContext.Provider>
  )
}
