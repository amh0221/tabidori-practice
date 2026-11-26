// C안 화면 — 메시지 + 서버가 넣는 데이터(스팟 · 사실)를 받아 작은 렌더러로 그린다
import { useState } from 'react'
import { type Facts, SPOTS } from '../data'
import MiniSurface from './MiniSurface'
import { paperRegistry } from './registry'
import { apply, audit, empty, isFatal } from './surface'

export const CATALOG_ID = 'https://tabidori.dev/catalogs/paper/v1.json'

export default function MiniScreen(p: {
  messages: unknown[]
  facts: Facts
  onEvent: (line: string) => void
}) {
  const [state] = useState(() => {
    let s = apply(empty(), p.messages, CATALOG_ID)
    // 서버가 붙이는 사실 — Claude 출력 뒤에 데이터 모델로 넣는다
    for (const id of s.surfaces.keys()) {
      s = apply(
        s,
        [
          { version: '1.0', updateDataModel: { surfaceId: id, path: '/spots', value: SPOTS } },
          { version: '1.0', updateDataModel: { surfaceId: id, path: '/facts', value: p.facts } },
        ],
        CATALOG_ID,
      )
    }
    const known = new Set(Object.keys(paperRegistry))
    const audits = new Map([...s.surfaces.values()].map((x) => [x.id, audit(x, known)]))
    const problems = [...s.errors, ...[...audits.values()].flat()]
    // 순환 · root 없음은 그 자리만 비울 수 없다 — 화면째 대체한다
    const blocked = new Set([...audits].filter(([, e]) => e.some(isFatal)).map(([id]) => id))
    return { s, problems, blocked }
  })
  return (
    <div>
      {[...state.s.surfaces.values()].map((surface) =>
        state.blocked.has(surface.id) ? (
          <p key={surface.id} className="gp-note">
            이 화면은 보여 드릴 수 없어요
          </p>
        ) : (
          <MiniSurface
            key={surface.id}
            surface={surface}
            registry={paperRegistry}
            onAction={(e) => p.onEvent(`${e.name} ${JSON.stringify(e.context)}`)}
          />
        ),
      )}
      {state.problems.map((m) => (
        <p key={m} className="gp-note caution">
          ⚠ {m}
        </p>
      ))}
    </div>
  )
}
