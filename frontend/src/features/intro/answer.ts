import type { ActionEvent } from '../../renderer/surfaceState'
import { formatKoreanDate } from '../../ui/date/dates'

/**
 * 부품을 누른 것 → 내 답장 글. 칩 · 날짜는 누르는 것이 곧 대답이라 [확인] 단추를 두지 않는다.
 * 이벤트 이름은 Claude 가 그때그때 짓는다(pick_time · choose_matcha …) — 그래서 이름이 아니라 실린 값으로 가른다.
 * 질문은 Claude 가 대화 기록에서 자기가 그린 화면으로 안다. 그 밖의 동작(담기 등)은 아직 없음 → null
 */
export function answerText(e: ActionEvent): string | null {
  const { value, date } = e.context
  if (typeof value === 'string' && value.trim()) return value.trim()
  if (typeof date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(date)) return formatKoreanDate(date)
  return null
}

/** 묻는 부품. 고르는 것도, 입력란에 직접 적는 것도 같은 답장이 된다 */
const ASKS = new Set(['ChoiceChips', 'DateAsk'])

/** 이 화면(메시지들)에 묻는 부품이 있나 */
export function hasAsk(messages: unknown[]): boolean {
  return messages.some((m) => {
    const msg = m as {
      createSurface?: { components?: { component?: string }[] }
      updateComponents?: { components?: { component?: string }[] }
    }
    const parts = msg.createSurface?.components ?? msg.updateComponents?.components ?? []
    return parts.some((c) => ASKS.has(c.component ?? ''))
  })
}
