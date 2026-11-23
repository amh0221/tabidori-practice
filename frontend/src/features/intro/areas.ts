// 설계: notes/intake.md
// 착지할 지역의 카메라. 지역 이름은 서버 목록(backend/app/domains/areas)과 같다
import type { Camera } from '../../map/maps3d'

type Landing = { high: Camera; low: Camera }

// 급강하 전(high) → 착지(low). 높이 · 기울기는 지역마다 같게 둔다
function landing(lat: number, lng: number): Landing {
  return {
    high: { lat, lng, range: 9000, tilt: 62, heading: 10 },
    low: { lat, lng, range: 1500, tilt: 55, heading: 10 },
  }
}

const KYOTO = landing(35.0035, 135.768) // 시조 가와라마치 부근

const AREA_LANDINGS: Record<string, Landing> = {
  교토: KYOTO,
  오사카: landing(34.6873, 135.5259), // 오사카성 천수각
}

export const DEFAULT_AREA = '교토'

/** 칸에 쓴 지역 → 내려앉을 지역. 목록에 없으면(직접 쓴 '도쿄' 등) 기본 지역 */
export function landingArea(where: string): string {
  const name = where.trim()
  return name in AREA_LANDINGS ? name : DEFAULT_AREA
}

export function landingCamera(area: string): Landing {
  return AREA_LANDINGS[area] ?? KYOTO
}
