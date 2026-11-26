// 시작 연출의 단계와 시각(ms). 연출 시간은 여기 한 곳에서만 정한다
// [접어서 날리기]부터 끝까지 4초 이내 — 매번 보는 첫 화면이라 길면 기다림이 된다. 건너뛰기 · 동작 줄이기면 바로 done

export const PHASES = [
  'write', // 일정표를 쓰는 중
  'filled', // 어드바이저가 받아 적음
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
export const LAUNCH_TIMELINE: ReadonlyArray<readonly [Phase, number]> = [
  ['fold', 0],
  ['plane', 350],
  ['hold', 750],
  ['windup', 1100],
  ['throw', 1300],
  ['fly', 1400],
  ['dive', 2600],
  ['land', 3300],
  ['done', 3900],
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
