// 설계: notes/intake.md
// "한 줄로 쓰기" → 칸 채우기. Claude가 문장의 뜻을 읽고, 서버가 날짜를 계산·검사해 돌려준다
// (POST /api/intake/read-line — backend/app/domains/intake). 여기서는 응답을 칸 모양으로 바꾸기만 한다
import type {
  Area,
  CreatePlanRequest,
  FieldNote,
  ReadLineResponse,
  TravelMode,
} from '../../api/client'

// 값은 DB 의 allowed_modes 와 같다(contracts TravelMode). 자전거는 11/19 제외
export type Mode = TravelMode

export interface Itinerary {
  /** 서버 지역 목록의 이름. 칩으로만 고른다 */
  area: string | null
  /** YYYY-MM-DD. 선택 사항 — 날짜가 필요한 곳은 [검증하기]뿐. 처음부터 요구하면 대강 정하고 떠나는 사람을 막는다 */
  date: string | null
  modes: Mode[]
  wish: string
}

export type FieldNotes = Partial<Record<FieldNote['field'], string>>

export const EMPTY_ITINERARY: Itinerary = { area: null, date: null, modes: [], wish: '' }

export const MODE_LABEL: Record<Mode, string> = {
  walk: '도보',
  transit: '전철',
  car: '렌터카',
}

// "다음 주 일요일"은 한 주 뒤 일요일로 읽힐 수 있어 예시 문장에서 쓰지 않는다
export const EXAMPLE_LINE = '돌아오는 일요일 교토, 걸어서랑 전철로. 단풍이랑 말차!'

/** 지역 없이 날리려 할 때 — 새가 내려앉을 곳이 있어야 한다 */
export const NEED_AREA = '어디로 갈지 골라 주세요'

/** 지역 이름은 있는데 목록(GET /api/areas)을 못 불러와 번호를 모를 때 */
export const NO_AREA_LIST = '지역 목록을 불러오지 못했어요. 새로고침해 주세요'

/** 일정표 → 일정 만들기(POST /api/plans). 지역 번호를 못 찾으면 null.
 * 이동수단을 안 골랐으면 보내지 않는다 — 서버가 도보 · 전철로 채운다 */
export function planSeed(trip: Itinerary, areas: readonly Area[]): CreatePlanRequest | null {
  const area = areas.find((a) => a.name === trip.area)
  if (!area) return null
  return {
    area_id: area.area_id,
    date: trip.date,
    ...(trip.modes.length > 0 && { allowed_modes: trip.modes }),
  }
}

export function fromReading(res: ReadLineResponse): { trip: Itinerary; notes: FieldNotes } {
  const notes: FieldNotes = {}
  for (const n of res.notes) notes[n.field] ??= n.message
  return {
    trip: { area: res.area, date: res.date, modes: res.modes, wish: res.wish ?? '' },
    notes,
  }
}

/** 사용자가 고친 칸의 메모는 지운다 — 고친 뒤에도 '준비 중'이 남아 있으면 틀린 안내가 된다 */
export function dropEditedNotes(
  notes: FieldNotes,
  before: Itinerary,
  after: Itinerary,
): FieldNotes {
  const next = { ...notes }
  if (before.area !== after.area) delete next.area
  if (before.date !== after.date) delete next.date
  if (before.modes.join() !== after.modes.join()) delete next.modes
  return next
}

/** 칸에 이미 뭔가 있으면 Enter로 날릴 때 받아 적기를 건너뛴다 (직접 고른 것을 덮어쓰지 않게) */
export function hasAnyField(t: Itinerary): boolean {
  return Boolean(t.area || t.date || t.wish || t.modes.length)
}
