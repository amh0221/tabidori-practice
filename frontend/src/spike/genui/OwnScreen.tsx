// B안 화면 — 자체 스키마(Screen = 부품 목록). 모르는 부품은 대체 화면으로
import { type Facts, SPOTS } from './data'
import { ChoiceChipsView, DateAskView, MapFocusView, NoteView, SpotCardView } from './PaperParts'

type Part =
  | { part: 'note'; text: string; tone?: 'info' | 'caution' }
  | { part: 'spot_cards'; items: { spot_id: string; reason: string }[] }
  | { part: 'choice_chips'; question: string; options: string[] }
  | { part: 'date_ask'; question: string }

export interface OwnScreenData {
  say: string
  parts: Part[]
  focus_spot: string | null
}

export default function OwnScreen(p: {
  screen: OwnScreenData
  facts: Facts
  onEvent: (line: string) => void
}) {
  return (
    <div className="gp-col">
      {p.screen.parts.map((part, i) => {
        switch (part.part) {
          case 'note':
            return <NoteView key={i} text={part.text} tone={part.tone} />
          case 'spot_cards':
            return (
              <div key={i} className="gp-row">
                {part.items.map((it) => (
                  <SpotCardView
                    key={it.spot_id}
                    spot={SPOTS[it.spot_id]}
                    spotId={it.spot_id}
                    reason={it.reason}
                    closed={p.facts.closed.includes(it.spot_id)}
                    rain={p.facts.weather === 'rain'}
                    onAdd={() => p.onEvent(`담기: ${it.spot_id}`)}
                  />
                ))}
              </div>
            )
          case 'choice_chips':
            return (
              <ChoiceChipsView
                key={i}
                question={part.question}
                options={part.options}
                onChoose={(v) => p.onEvent(`선택: ${v}`)}
              />
            )
          case 'date_ask':
            return (
              <DateAskView
                key={i}
                question={part.question}
                onPick={(iso) => p.onEvent(`날짜: ${iso}`)}
              />
            )
          default:
            return (
              <p key={i} className="gp-note caution">
                알 수 없는 부품 — 대체 화면
              </p>
            )
        }
      })}
      {p.screen.focus_spot && <MapFocusView spot={SPOTS[p.screen.focus_spot]} />}
    </div>
  )
}
