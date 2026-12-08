// 백엔드 호출은 전부 이 파일을 거친다. 부품 안에서 fetch 를 직접 부르지 않는다
// 응답 타입은 src/api/generated/schema.ts (OpenAPI 자동 생성)에서 가져온다
import type { components } from './generated/schema'

type Schemas = components['schemas']
export type HealthResponse = Schemas['HealthResponse']
export type Area = Schemas['Area']
export type ReadLineResponse = Schemas['ReadLineResponse']
export type FieldNote = Schemas['FieldNote']
export type TravelMode = ReadLineResponse['modes'][number]
// 서버 기본값이 있는 칸도 생성 타입에서는 필수로 나온다(openapi-typescript defaultNonNullable).
// 이동수단은 비워 보내면 서버가 도보 · 전철로 채운다
type PlanBody = Schemas['CreatePlanRequest']
export type CreatePlanRequest = Omit<PlanBody, 'allowed_modes'> &
  Partial<Pick<PlanBody, 'allowed_modes'>>
export type PlanResponse = Schemas['PlanResponse']
export type TrayResponse = Schemas['TrayResponse']
export type TrayItem = Schemas['TrayItem']
export type StartChatRequest = Schemas['StartChatRequest']
export type SendMessageRequest = Schemas['SendMessageRequest']
export type ChatEvent =
  Schemas['A2uiEvent'] | Schemas['SayEvent'] | Schemas['ErrorEvent'] | Schemas['EndEvent']

/** 상태 코드를 들고 있는 오류 — 409(이미 시작함)처럼 화면이 갈라 처리할 때 */
export class ApiError extends Error {
  readonly path: string
  readonly status: number

  constructor(path: string, status: number) {
    super(`${path} → ${status}`)
    this.path = path
    this.status = status
  }
}

const BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

// 익명 주인 쿠키(tabidori_anon)를 싣는다. 화면(5173)과 서버(8000)는 출처가 달라 기본값이면 빠진다
const WITH_COOKIE: RequestCredentials = 'include'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { ...init, credentials: WITH_COOKIE })
  if (!res.ok) throw new ApiError(path, res.status)
  return (await res.json()) as T
}

/** 스트림(SSE)을 POST 로 연다. 본문 읽기는 stream/ 이 한다 */
async function postStream(path: string, body: unknown, signal?: AbortSignal) {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
    signal,
    credentials: WITH_COOKIE,
  })
  if (!res.ok || !res.body) throw new ApiError(path, res.status)
  return res.body
}

const sendJson = <T>(method: string, path: string, body?: unknown) =>
  request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })

const postJson = <T>(path: string, body: unknown, signal?: AbortSignal) =>
  request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })

export const api = {
  health: () => request<HealthResponse>('/api/health'),
  /** 일정표 "어디로" 칸의 지역 목록과 착지 좌표 */
  areas: () => request<Area[]>('/api/areas'),
  /** 한 줄 → 일정표 칸. Claude가 읽고 서버가 날짜·지역·이동수단을 검사한다 */
  readLine: (line: string) => postJson<ReadLineResponse>('/api/intake/read-line', { line }),
  /** 착지 때 일정을 만든다. 처음이면 서버가 익명 주인 쿠키를 내려준다 */
  createPlan: (body: CreatePlanRequest, signal?: AbortSignal) =>
    postJson<PlanResponse>('/api/plans', body, signal),
  /** 일정 다시 불러오기 — 트레이가 다른 곳에서 바뀌었을 때(순서 바꾸기 409) */
  plan: (planId: string) => request<PlanResponse>(`/api/plans/${planId}`),
  /** 맨 뒤에 담는다. 바뀐 뒤의 트레이 전체가 온다 */
  addToTray: (planId: string, placeId: string) =>
    sendJson<TrayResponse>('POST', `/api/plans/${planId}/tray`, { place_id: placeId }),
  removeFromTray: (planId: string, placeId: string) =>
    sendJson<TrayResponse>('DELETE', `/api/plans/${planId}/tray/${encodeURIComponent(placeId)}`),
  /** 새 순서 전체. 들고 있던 버전이 지금과 다르면 409 — 옛 화면 순서로 덮어쓰지 않게 */
  reorderTray: (planId: string, placeIds: string[], version: number) =>
    sendJson<TrayResponse>('PUT', `/api/plans/${planId}/tray/order`, {
      place_ids: placeIds,
      tray_version: version,
    }),
  /** 착지 때 한 번. 첫 화면 조각이 SSE 로 온다 — 읽기는 stream/ 이 한다 */
  startChat: (planId: string, body: StartChatRequest, signal?: AbortSignal) =>
    postStream(`/api/plans/${planId}/chat/start`, body, signal),
  /** 착지 뒤 답장. 말과 다시 짠 화면 조각이 착지와 같은 모양으로 온다 */
  sendMessage: (planId: string, body: SendMessageRequest, signal?: AbortSignal) =>
    postStream(`/api/plans/${planId}/chat`, body, signal),
}
