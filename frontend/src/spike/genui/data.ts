// 스파이크용 가짜 데이터 — spike/genui/scenarios.py 와 같은 값. 서버(코드)가 아는 사실이다
export interface SpotInfo {
  name: string
  nameJa: string
  tags: string[]
  indoor: boolean
}

export const SPOTS: Record<string, SpotInfo> = {
  tofukuji: { name: '도후쿠지', nameJa: '東福寺', tags: ['단풍', '절'], indoor: false },
  eikando: { name: '에이칸도', nameJa: '永観堂', tags: ['단풍', '야경', '절'], indoor: false },
  nanzenji: { name: '난젠지', nameJa: '南禅寺', tags: ['단풍', '절', '산책'], indoor: false },
  kiyomizu: { name: '기요미즈데라', nameJa: '清水寺', tags: ['절', '전망'], indoor: false },
  ippodo: { name: '잇포도 차호', nameJa: '一保堂茶舗', tags: ['말차', '카페'], indoor: true },
  museum: { name: '교토 국립박물관', nameJa: '京都国立博物館', tags: ['박물관'], indoor: true },
}

export interface Facts {
  closed: string[]
  weather: string | null
}

export const FACTS_BY_SCENARIO: Record<string, Facts> = {
  'no-date': { closed: [], weather: null },
  'date-rain': { closed: ['ippodo'], weather: 'rain' },
  'area-only': { closed: [], weather: null },
}
