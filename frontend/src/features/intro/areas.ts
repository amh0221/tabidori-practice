// 설계: notes/itinerary-sheet.md
// 착지 카메라. 지역과 중심 좌표는 서버가 준다(GET /api/areas). 높이 · 기울기는 지역마다 같게 둔다
import type { Area } from '../../api/client'
import type { Camera } from '../../map/maps3d'

export interface Landing {
  /** 급강하 전 */
  high: Camera
  /** 착지 */
  low: Camera
}

export function landing({ lat, lng }: Pick<Area, 'lat' | 'lng'>): Landing {
  return {
    high: { lat, lng, range: 9000, tilt: 62, heading: 10 },
    low: { lat, lng, range: 1500, tilt: 55, heading: 10 },
  }
}

/** 이름으로 착지 카메라를 찾는다. 목록에 없으면 null — 그때는 카메라를 움직이지 않는다 */
export function landingFor(areas: readonly Area[], name: string | null): Landing | null {
  const a = areas.find((x) => x.name === name)
  return a ? landing(a) : null
}
