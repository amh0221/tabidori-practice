// "한 줄로 쓰기" → 칸 채우기.
// 스파이크에서는 고정된 예시 값으로 채운다. 실제로는 Claude 가 문장을 날짜·도시·이동수단으로 나눈다 (에이전트 작업 때 교체)

// 값은 DB 의 allowed_modes 와 같다. 자전거는 11/19 제외 — 일본 자전거 경로를 주는 API 가 없다 (DB설계 6장)
export type Mode = 'walk' | 'transit' | 'car'

export interface Itinerary {
  where: string
  when: string
  modes: Mode[]
  wish: string
}

export const MODE_LABEL: Record<Mode, string> = {
  walk: '도보',
  transit: '전철',
  car: '렌터카',
}

export const EXAMPLE_LINE = '돌아오는 일요일 교토, 걸어서랑 전철로. 단풍이랑 말차!'

/** 돌아오는 일요일. 오늘이 일요일이어도 7일 뒤. ("다음 주 일요일"은 한 주 뒤 일요일로 읽힐 수 있어 예시 문장에서 쓰지 않는다) */
export function nextSunday(today: Date): Date {
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  const add = 7 - d.getDay() || 7
  d.setDate(d.getDate() + add)
  return d
}

export function formatKoreanDate(d: Date): string {
  const days = ['일', '월', '화', '수', '목', '금', '토']
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${days[d.getDay()]}요일`
}

export function fillFromExample(today: Date): Itinerary {
  return {
    where: '교토 · 당일치기',
    when: formatKoreanDate(nextSunday(today)),
    modes: ['walk', 'transit'],
    wish: '단풍 구경하고, 말차 디저트',
  }
}
