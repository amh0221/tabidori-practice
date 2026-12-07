// 갤러리 · 테스트가 같이 쓰는 견본. 실제 Claude 출력은 contracts/fixtures/genui/ 에 있다.
// 앱 코드는 이 파일을 import 하지 않는다 — 견본 출력이 배포 번들에 들어간다
import { CATALOG_ID, type Facts, type SpotView, type SurfaceData } from './types'

export interface Output {
  scenario: string
  title: string
  model: string
  say: string | null
  messages: unknown[]
  /** 실측 스크립트가 받은 출력에만 있다. problems 가 있으면 Claude 가 문법을 틀려 일부가 빠진 출력 */
  measure?: { problems: string[] }
}

const files = import.meta.glob<Output>('../../../contracts/fixtures/genui/*-*.json', {
  eager: true,
  import: 'default',
})
const data = Object.values(
  import.meta.glob<{
    spots: Record<string, SpotView>
    factsByScenario: Record<string, Partial<Facts>>
  }>('../../../contracts/fixtures/genui/data.json', { eager: true, import: 'default' }),
)[0]!

export const SPOTS = data.spots

/** 파일 이름(확장자 없이) → 출력 */
export const OUTPUTS = Object.fromEntries(
  Object.entries(files).map(([path, o]) => [path.split('/').pop()!.replace('.json', ''), o]),
)

// 서버는 기본값까지 채워 보낸다(생성 타입도 그렇게 적혀 있다). 견본은 필요한 칸만 쓰고 여기서 채운다
const fill = (f: Partial<Facts> = {}): Facts => ({ closures: {}, weather: null, ...f })

export const factsFor = (scenario: string): Facts => fill(data.factsByScenario[scenario])

const surfaceIds = (messages: unknown[]) =>
  messages.flatMap((m) => {
    const id = (m as { createSurface?: { surfaceId?: string } }).createSurface?.surfaceId
    return id ? [id] : []
  })

/** 서버가 하는 일 — Claude 출력 뒤에 데이터 모델(스팟 · 사실)을 넣는다 */
export function withData(messages: unknown[], d: SurfaceData): unknown[] {
  return [
    ...messages,
    ...surfaceIds(messages).map((surfaceId) => ({
      version: '1.0',
      updateDataModel: { surfaceId, path: '/', value: d },
    })),
  ]
}

/** 부품 몇 개로 화면 하나 — 갤러리의 상태 견본용 */
export function sample(components: object[], facts: Partial<Facts> = {}, spots = SPOTS): unknown[] {
  // 다른 부품의 자식이 아닌 것만 root 아래에 둔다
  const kids = new Set(components.flatMap((c) => (c as { children?: string[] }).children ?? []))
  const ids = components.map((c) => (c as { id: string }).id).filter((id) => !kids.has(id))
  return withData(
    [
      {
        version: '1.0',
        createSurface: {
          surfaceId: 'sample',
          catalogId: CATALOG_ID,
          components: [...components, { id: 'root', component: 'Column', children: ids }],
        },
      },
    ],
    { spots, facts: fill(facts) },
  )
}
