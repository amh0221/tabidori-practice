// A안 화면 — Claude 의 A2UI 메시지 + 서버가 넣는 데이터 모델(스팟 · 사실)을 받아 그린다
import { A2uiSurface } from '@a2ui/react'
import { MessageProcessor } from '@a2ui/web_core/v1_0'
import { useEffect, useState } from 'react'
import { paperCatalog } from './a2uiCatalog'
import { type Facts, SPOTS } from './data'

export default function A2uiScreen(p: {
  messages: unknown[]
  facts: Facts
  onEvent: (line: string) => void
}) {
  const [state] = useState(() => {
    const errors: string[] = []
    const proc = new MessageProcessor([paperCatalog], (a) => p.onEvent(`이벤트: ${a.name}`), {
      errorHandler: (e) => errors.push(JSON.stringify(e).slice(0, 200)),
      reportErrorsOnly: true,
    })
    try {
      proc.processMessages(p.messages as never)
      for (const id of proc.model.surfacesMap.keys()) {
        proc.processMessages([
          { version: '1.0', updateDataModel: { surfaceId: id, path: '/spots', value: SPOTS } },
          { version: '1.0', updateDataModel: { surfaceId: id, path: '/facts', value: p.facts } },
        ] as never)
      }
    } catch (e) {
      errors.push(String(e).slice(0, 200))
    }
    return { proc, errors }
  })
  const [surfaces] = useState(() => Array.from(state.proc.model.surfacesMap.values()))
  useEffect(() => () => state.proc.dispose(), [state])
  return (
    <div>
      {surfaces.map((s) => (
        <A2uiSurface key={s.id} surface={s} />
      ))}
      {state.errors.map((e) => (
        <p key={e} className="gp-note caution">
          처리 오류: {e}
        </p>
      ))}
    </div>
  )
}
