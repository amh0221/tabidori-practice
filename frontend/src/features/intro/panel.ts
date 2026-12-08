// 대화 패널 자리 — 종이새가 선회해 와서 펼쳐지는 곳과 패널을 그리는 곳(landing.css .advisor)이 같아야 한다

export interface Rect {
  left: number
  top: number
  width: number
  height: number
}

/** 착지 → 선회 → 패널 자리까지(초). 착지(land)가 시작된 때부터 잰다 */
export const TURN_S = 1.45
/** 패널 자리에서 종이새가 평평한 종이로 펼쳐지는 시간(초) */
export const UNFOLD_S = 1.0

/** 아래 트레이(종이 벽) 높이와 위아래 여백 — tray.css 의 .tray 와 맞춘다 */
export const TRAY_H = 200
export const TRAY_GAP = 16
/** 접은 트레이(요약 · [검증하기] 띠) 높이 */
export const TRAY_FOLDED_H = 56
/** 대화 패널은 트레이 위에서 끝난다(시안 12/01) */
export const PANEL_BOTTOM = TRAY_GAP + TRAY_H + TRAY_GAP

/** 대화 패널 자리(화면 px) — landing.css 의 .advisor 위치와 맞춘다 */
export function panelRect(): Rect {
  const w = window.innerWidth
  const h = window.innerHeight
  if (w <= 600) return { left: 12, top: h * 0.5 - 12, width: w - 24, height: h * 0.5 }
  const width = Math.min(360, w - 48)
  return { left: w - 24 - width, top: 24, width, height: h - 24 - PANEL_BOTTOM }
}
