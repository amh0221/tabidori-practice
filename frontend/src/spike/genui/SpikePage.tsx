// 생성형 UI 스파이크 — 같은 입력을 A(A2UI) · B(자체 스키마)로 조립한 첫 화면을 나란히 본다.
// 개발 서버에서 ?spike=genui 로 연다. 결정이 나면 이 폴더째 지운다(설계: notes/generative-ui.md)
import { useState } from 'react'
import A2uiScreen from './A2uiScreen'
import { onSpikeEvent } from './a2uiCatalog'
import { FACTS_BY_SCENARIO } from './data'
import MiniScreen from './mini/MiniScreen'
import OwnScreen, { type OwnScreenData } from './OwnScreen'
import '../../features/intro/intro.css'

interface Result {
  approach: 'a2ui' | 'own'
  scenario: string
  title: string
  run: number
  model: string
  valid: boolean
  say?: string
  total_s?: number
  first_token_s?: number
  usage?: { in: number; out: number }
  parts?: string[]
  problems?: string[]
  error?: string
  messages?: unknown[]
  screen?: OwnScreenData
}

// spike/genui/results 의 파일을 fixtures 로 복사해 둔다
const files = import.meta.glob<Result>('./fixtures/*.json', { eager: true, import: 'default' })
const results = Object.values(files)
const scenarios = [...new Map(results.map((r) => [r.scenario, r.title])).entries()]
const runs = [...new Set(results.map((r) => r.run))].sort()

function Meta({ r }: { r: Result | undefined }) {
  if (!r) return <p className="gp-focus">결과 없음</p>
  return (
    <p className="gp-focus">
      {r.model} · {r.valid ? '유효' : `실패: ${r.error}`} · 전체 {r.total_s ?? '-'}s
      {r.first_token_s !== undefined && ` · 첫 토큰 ${r.first_token_s}s`} · 출력{' '}
      {r.usage?.out ?? '-'}토큰
      {r.problems?.length ? ` · ⚠ ${r.problems.join(', ')}` : ''}
    </p>
  )
}

export default function SpikePage() {
  const [scenario, setScenario] = useState(scenarios[0]?.[0] ?? '')
  const [run, setRun] = useState(runs[runs.length - 1] ?? 0)
  const [log, setLog] = useState<string[]>([])
  const add = (line: string) => setLog((l) => [line, ...l].slice(0, 8))
  // 부품 안의 선택을 기록으로 받는다(스파이크 전용 — 렌더마다 같은 함수로 덮는다)
  onSpikeEvent(add)

  const pick = (a: Result['approach']) =>
    results.find((r) => r.approach === a && r.scenario === scenario && r.run === run)
  const a = pick('a2ui')
  const b = pick('own')
  const facts = FACTS_BY_SCENARIO[scenario] ?? { closed: [], weather: null }
  const key = `${scenario}-${run}`

  return (
    <main className="gp-spike">
      <header>
        <h1>생성형 UI 스파이크</h1>
        <div className="gp-chips">
          {scenarios.map(([k, t]) => (
            <button
              key={k}
              type="button"
              aria-pressed={k === scenario}
              onClick={() => setScenario(k)}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="gp-chips">
          {runs.map((n) => (
            <button key={n} type="button" aria-pressed={n === run} onClick={() => setRun(n)}>
              {n === 0 ? '손 예시' : `${n}회차`}
            </button>
          ))}
        </div>
      </header>
      <div className="gp-cols">
        <section>
          <h2>A · A2UI (Express)</h2>
          <Meta r={a} />
          {a?.say && <p className="gp-say">💬 {a.say}</p>}
          {a?.valid && a.messages && (
            <A2uiScreen key={key} messages={a.messages} facts={facts} onEvent={add} />
          )}
        </section>
        <section>
          <h2>C · A2UI 형식 + 작은 렌더러</h2>
          <Meta r={a} />
          {a?.valid && a.messages && (
            <MiniScreen key={key} messages={a.messages} facts={facts} onEvent={add} />
          )}
        </section>
        <section>
          <h2>B · 자체 스키마</h2>
          <Meta r={b} />
          {b?.say && <p className="gp-say">💬 {b.say}</p>}
          {b?.valid && b.screen && (
            <OwnScreen key={key} screen={b.screen} facts={facts} onEvent={add} />
          )}
        </section>
      </div>
      <ol className="gp-log" aria-label="이벤트 기록">
        {log.map((l, i) => (
          <li key={i}>{l}</li>
        ))}
      </ol>
    </main>
  )
}
