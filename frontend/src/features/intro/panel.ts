// 대화 패널 자리 — 종이새가 선회해 오는 곳과 패널을 그리는 곳(landing.css .advisor)이 같아야 한다

/** 대화 패널 가운데(px). 종이새가 선회해 이리로 온다 — landing.css 의 .advisor 위치와 맞춘다 */
export function panelCenter(): { x: number; y: number } {
  const w = window.innerWidth
  const h = window.innerHeight
  if (w <= 600) return { x: w / 2, y: h * 0.75 }
  return { x: w - 24 - Math.min(360, w - 48) / 2, y: h / 2 }
}
