// 설계: notes/intake.md
// "한 줄로 쓰기" → 칸 채우기. Claude가 문장의 뜻을 읽고, 서버가 날짜를 계산·검사해 돌려준다
// (POST /api/intake/read-line — backend/app/domains/intake). 여기서는 응답을 칸 모양으로 바꾸기만 한다
import type { FieldNote, ReadLineResponse, TravelMode } from '../../api/client'

// 값은 DB 의 allowed_modes 와 같다(contracts TravelMode). 자전거는 11/19 제외
export type Mode = TravelMode

export interface Itinerary {
  where: string
  /** 화면에 보이는 날짜 글자 */
  when: string
  /** 서버가 계산한 날짜(YYYY-MM-DD). 사람이 날짜 칸을 직접 고치면 null — 달력 이슈에서 다시 맞춘다 */
  date: string | null
  modes: Mode[]
  wish: string
}

export type FieldNotes = Partial<Record<FieldNote['field'], string>>

export const EMPTY_ITINERARY: Itinerary = { where: '', when: '', date: null, modes: [], wish: '' }

export const MODE_LABEL: Record<Mode, string> = {
  walk: '도보',
  transit: '전철',
  car: '렌터카',
}

// "다음 주 일요일"은 한 주 뒤 일요일로 읽힐 수 있어 예시 문장에서 쓰지 않는다
export const EXAMPLE_LINE = '돌아오는 일요일 교토, 걸어서랑 전철로. 단풍이랑 말차!'

const DAYS = ['일', '월', '화', '수', '목', '금', '토']

/** "2026-11-29" → "11월 29일 일요일". new Date("2026-11-29")는 UTC로 읽혀 시간대에 따라 하루 밀리므로 쪼개서 만든다 */
export function formatKoreanDate(iso: string, thisYear = new Date().getFullYear()): string {
  const [y = 0, m = 1, d = 1] = iso.split('-').map(Number)
  const day = new Date(y, m - 1, d).getDay()
  // 지난 날짜를 내년으로 읽은 경우 — 연도가 없으면 지난 날을 받아 적은 것처럼 보인다
  const year = y === thisYear ? '' : `${y}년 `
  return `${year}${m}월 ${d}일 ${DAYS[day]}요일`
}

export function fromReading(
  res: ReadLineResponse,
  thisYear = new Date().getFullYear(),
): { trip: Itinerary; notes: FieldNotes } {
  const notes: FieldNotes = {}
  for (const n of res.notes) notes[n.field] ??= n.message
  return {
    trip: {
      where: res.area ?? '',
      when: res.date ? formatKoreanDate(res.date, thisYear) : '',
      date: res.date ?? null,
      modes: res.modes,
      wish: res.wish ?? '',
    },
    notes,
  }
}

/** 칸에 이미 뭔가 써 있으면 Enter로 날릴 때 받아 적기를 건너뛴다 (직접 쓴 것을 덮어쓰지 않게) */
/** 사용자가 고친 칸의 메모는 지운다 — 고친 뒤에도 '준비 중'이 남아 있으면 틀린 안내가 된다 */
export function dropEditedNotes(
  notes: FieldNotes,
  before: Itinerary,
  after: Itinerary,
): FieldNotes {
  const next = { ...notes }
  if (before.where !== after.where) delete next.area
  if (before.when !== after.when) delete next.date
  if (before.modes.join() !== after.modes.join()) delete next.modes
  return next
}

export function hasAnyField(t: Itinerary): boolean {
  return Boolean(t.where || t.when || t.wish || t.modes.length)
}
