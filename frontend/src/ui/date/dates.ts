// 설계: notes/itinerary-sheet.md
// 날짜 칸의 계산. 값은 "YYYY-MM-DD"(서버와 같은 모양)로 들고, 화면에서만 Date 로 바꾼다
// new Date("2026-11-29")는 UTC 자정으로 읽혀 시간대에 따라 하루 밀리므로 문자열을 쪼갠다

const DAYS = ['일', '월', '화', '수', '목', '금', '토']

export function fromIso(iso: string): Date {
  const [y = 0, m = 1, d = 1] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function toIso(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

/** 오늘(자정) */
export function startOfToday(now = new Date()): Date {
  return new Date(now.getFullYear(), now.getMonth(), now.getDate())
}

/** 다가오는 일요일. 오늘이 일요일이면 다음 일요일 — 서버의 '돌아오는 일요일'과 같은 규칙 */
export function upcomingSunday(today: Date): Date {
  const ahead = (7 - today.getDay()) % 7 || 7
  return new Date(today.getFullYear(), today.getMonth(), today.getDate() + ahead)
}

/** "2026-11-29" → "11월 29일 일요일". 올해가 아니면 연도까지 */
export function formatKoreanDate(iso: string, thisYear = new Date().getFullYear()): string {
  const d = fromIso(iso)
  // 지난 날짜를 내년으로 읽은 경우 — 연도가 없으면 지난 날을 받아 적은 것처럼 보인다
  const year = d.getFullYear() === thisYear ? '' : `${d.getFullYear()}년 `
  return `${year}${d.getMonth() + 1}월 ${d.getDate()}일 ${DAYS[d.getDay()]}요일`
}
