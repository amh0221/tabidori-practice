// 시작 연출의 단계와 시각(ms). 연출 시간은 여기 한 곳에서만 정한다
// [접어서 날리기]부터 끝까지 4초 이내 — 매번 보는 첫 화면이라 길면 기다림이 된다. 건너뛰기 · 동작 줄이기면 바로 done

export const PHASES = [
  'write', // 일정표를 쓰는 중
  'filled', // 어드바이저가 받아 적음
  'stamp', // 우표 위에 소인이 찍힘 — 편지를 부친다
  'fold', // 종이가 접히기 시작
  'plane', // 종이새 모양
  'hold', // 손이 올라와 잡음 (1인칭)
  'windup', // 뒤로 젖힘
  'throw', // 던짐
  'fly', // 새 등 뒤 시점으로 비행
  'dive', // 급강하
  'land', // 착지
  'done',
] as const

export type Phase = (typeof PHASES)[number]

/** [접어서 날리기]를 누른 시각을 0으로 한 각 단계의 시작 시각 */
// 소인(0.3초)이 들어오면서 4초 안에 맞추려고 접기 · 손 동작을 조금씩 줄였다(12/03). 비행 · 급강하 · 착지 길이는 그대로
export const LAUNCH_TIMELINE: ReadonlyArray<readonly [Phase, number]> = [
  ['stamp', 0],
  ['fold', 300],
  ['plane', 600],
  ['hold', 950],
  ['windup', 1250],
  ['throw', 1400],
  ['fly', 1500],
  ['dive', 2700],
  ['land', 3400],
  ['done', 4000],
]

/** [적어 줘] 손글씨가 다 적히는 시간 (intro.css .reveal 의 지연 + 길이와 맞춘다) */
export const FILL_MS = 1700

export const LAUNCH_TOTAL_MS = LAUNCH_TIMELINE[LAUNCH_TIMELINE.length - 1]![1]

export function reached(current: Phase, target: Phase): boolean {
  return PHASES.indexOf(current) >= PHASES.indexOf(target)
}

/** CSS 에서 `.at-fold .paper {...}` 처럼 "이 단계에 도달했으면" 을 쓰기 위한 클래스 목록 */
export function reachedClasses(current: Phase): string {
  return PHASES.filter((p) => reached(current, p))
    .map((p) => `at-${p}`)
    .join(' ')
}
