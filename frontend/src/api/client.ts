// 백엔드 호출은 전부 이 파일을 거친다. 부품 안에서 fetch 를 직접 부르지 않는다
// 응답 타입은 src/api/generated/schema.ts (OpenAPI 자동 생성)에서 가져온다
import type { components } from './generated/schema'

type Schemas = components['schemas']
export type HealthResponse = Schemas['HealthResponse']
export type Area = Schemas['Area']
export type ReadLineResponse = Schemas['ReadLineResponse']
export type FieldNote = Schemas['FieldNote']
export type TravelMode = ReadLineResponse['modes'][number]

const BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init)
  if (!res.ok) throw new Error(`${path} → ${res.status}`)
  return (await res.json()) as T
}

const postJson = <T>(path: string, body: unknown) =>
  request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

export const api = {
  health: () => request<HealthResponse>('/api/health'),
  /** 일정표 "어디로" 칸의 지역 목록과 착지 좌표 */
  areas: () => request<Area[]>('/api/areas'),
  /** 한 줄 → 일정표 칸. Claude가 읽고 서버가 날짜·지역·이동수단을 검사한다 */
  readLine: (line: string) => postJson<ReadLineResponse>('/api/intake/read-line', { line }),
}
