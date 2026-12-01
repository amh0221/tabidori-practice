// 카탈로그 타입 — contracts/ui_parts.py 에서 자동 생성된 타입을 이름만 붙여 쓴다(직접 정의하지 않는다)
import type { components } from '../api/generated/schema'

type S = components['schemas']
export type UiComponent = S['UiComponent']
export type PartName = UiComponent['component']
export type Sticker = NonNullable<S['NoteComponent']['sticker']>
export type SpotView = S['SpotView']
export type Facts = S['Facts']
export type SurfaceData = S['SurfaceData']
export type Badge = NonNullable<Facts['closures']>[string]

/** 카탈로그 주소. 서버(ui_parts.CATALOG_ID)와 같아야 메시지를 받는다 — 견본 출력 테스트가 맞춰 본다 */
export const CATALOG_ID = 'https://tabidori.dev/catalogs/paper/v1.json'
