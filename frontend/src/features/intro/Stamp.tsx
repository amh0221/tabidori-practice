// 우표 · 소인. 종이새가 물어 나르는 편지라서 — 처음 일정표(PaperSheet)에 붙여 보내고, 도착한 대화 패널 머리에 그대로 있다.
// 우표 그림은 일본풍 여러 장 중 하나를 그때마다 고른다(STAMP_KINDS).
import type { JSX } from 'react'
import './stamp.css'

const ART: (() => JSX.Element)[] = [
  // 도리이
  () => (
    <>
      <rect x="2" y="3" width="36" height="4" rx="1.5" className="ink-red" />
      <rect x="6" y="10" width="28" height="2.5" className="ink-red" />
      <rect x="9" y="7" width="3.5" height="26" className="ink-red" />
      <rect x="27.5" y="7" width="3.5" height="26" className="ink-red" />
    </>
  ),
  // 천수각
  () => (
    <>
      <path
        d="M14 9 L20 4 L26 9 Z M10 17 L20 10 L30 17 Z M7 26 L20 18 L33 26 Z"
        className="ink-blue"
      />
      <rect x="12" y="26" width="16" height="7" className="ink-blue-soft" />
    </>
  ),
  // 후지산과 해
  () => (
    <>
      <circle cx="30" cy="9" r="5" className="ink-red" />
      <path d="M2 32 L17 11 L32 32 Z" className="ink-blue" />
      <path d="M13 16.5 L17 11 L21 16.5 L19 15 L17 17 L15 15 Z" className="ink-paper" />
    </>
  ),
  // 주먹밥
  () => (
    <>
      <path
        d="M20 4 C24 4 36 26 34 29 C32 32 8 32 6 29 C4 26 16 4 20 4 Z"
        className="ink-paper ink-line"
      />
      <rect x="13" y="22" width="14" height="10" rx="1" className="ink-blue" />
    </>
  ),
  // 다루마
  () => (
    <>
      <ellipse cx="20" cy="19" rx="13" ry="14" className="ink-red" />
      <ellipse cx="20" cy="15" rx="7.5" ry="6.5" className="ink-paper" />
      <circle cx="17.5" cy="15" r="1.4" className="ink-blue" />
      <circle cx="22.5" cy="15" r="1.4" className="ink-blue" />
    </>
  ),
  // 등롱
  () => (
    <>
      <rect x="14" y="2" width="12" height="4" rx="1" className="ink-blue" />
      <rect x="9" y="6" width="22" height="22" rx="9" className="ink-red" />
      <path d="M10 13 H30 M9.5 18 H30.5 M10 23 H30" className="ink-paper-line" />
      <rect x="14" y="28" width="12" height="4" rx="1" className="ink-blue" />
    </>
  ), // 빨간 원통 우체통 — 편지를 부치는 곳
  () => (
    <>
      <path d="M11 10 Q20 1 29 10 Z" className="ink-red" />
      <rect x="11" y="9" width="18" height="21" className="ink-red" />
      <rect x="14.5" y="13" width="11" height="2.2" rx="1" className="ink-blue" />
      <rect x="9" y="30" width="22" height="3" rx="1" className="ink-blue" />
    </>
  ),
  // 붉은 아치 다리
  () => (
    <>
      <path d="M3 25 Q20 6 37 25" className="ink-red-line" />
      <path
        d="M3 19 Q20 1 37 19 M11 13 V19 M20 10 V15 M29 13 V19"
        className="ink-red-line is-thin"
      />
      <path d="M2 31 Q6 28 10 31 T18 31 T26 31 T34 31 T38 31" className="ink-blue-line" />
    </>
  ),
  // 신칸센
  () => (
    <>
      <path d="M2 14 H22 Q34 14 38 25 H2 Z" className="ink-paper ink-line" />
      <path
        d="M5 17 h3.5 v2.5 h-3.5 Z M11 17 h3.5 v2.5 h-3.5 Z M17 17 h3.5 v2.5 h-3.5 Z"
        className="ink-blue"
      />
      <rect x="2" y="22" width="35" height="1.6" className="ink-blue" />
      <path d="M2 29 H38" className="ink-blue-line" />
    </>
  ),
  // 초밥
  () => (
    <>
      <ellipse cx="20" cy="25" rx="15" ry="6" className="ink-paper ink-line" />
      <path d="M3 20 Q20 8 37 18 Q22 24 3 20 Z" className="ink-red" />
      <rect x="17" y="15" width="6" height="15" rx="1" className="ink-blue" />
    </>
  ),
  // 당고
  () => (
    <>
      <path d="M20 2 V33" className="ink-blue-line" />
      <circle cx="20" cy="9" r="5.5" className="ink-red" />
      <circle cx="20" cy="18" r="5.5" className="ink-paper ink-line" />
      <circle cx="20" cy="27" r="5.5" className="ink-blue-soft" />
    </>
  ),
  // 말차 찻잔
  () => (
    <>
      <path d="M15 5 Q13 8 15 11 M20 4 Q18 7 20 10 M25 5 Q23 8 25 11" className="ink-blue-line" />
      <path d="M6 15 H34 Q33 31 20 31 Q7 31 6 15 Z" className="ink-blue" />
      <ellipse cx="20" cy="15" rx="14" ry="3" className="ink-paper ink-line" />
      <path d="M10 22 H30" className="ink-paper-line" />
    </>
  ),
  // 종이학 — 목 · 꼬리 · 위로 선 날개 · 마름모 몸통
  () => (
    <>
      <path d="M13 22 L4 6 L16 21 Z M4 6 L1.5 9.5 L5.5 8 Z" className="ink-paper ink-line" />
      <path d="M27 22 L37 7 L24 21 Z" className="ink-paper ink-line" />
      <path d="M8 23 L20 18 L32 23 L20 29 Z" className="ink-paper ink-line" />
      <path d="M15 21 L23 2 L25 21 Z" className="ink-paper ink-line" />
      <circle cx="4.2" cy="6.6" r="1.3" className="ink-red" />
    </>
  ),
  // 마네키네코
  () => (
    <>
      <path d="M11 13 L12 6 L16 11 Z M29 13 L28 6 L24 11 Z" className="ink-paper ink-line" />
      <path d="M10 33 V19 Q10 10 20 10 Q30 10 30 19 V33 Z" className="ink-paper ink-line" />
      <rect x="27" y="4" width="5.5" height="10" rx="2.7" className="ink-paper ink-line" />
      <rect x="13" y="20" width="14" height="2" className="ink-red" />
      <circle cx="20" cy="24" r="2.6" className="ink-red" />
      <circle cx="16.5" cy="15.5" r="1" className="ink-blue" />
      <circle cx="23.5" cy="15.5" r="1" className="ink-blue" />
    </>
  ),
  // 화지 우산(위에서 본 모습)
  () => (
    <>
      <circle cx="20" cy="17" r="15" className="ink-red" />
      <path
        d="M20 2 V32 M5 17 H35 M9.4 6.4 L30.6 27.6 M30.6 6.4 L9.4 27.6"
        className="ink-paper-line"
      />
      <circle cx="20" cy="17" r="3" className="ink-paper" />
    </>
  ),
]

/** 우표 그림의 가짓수. 고르는 쪽(IntroScreen)이 0 이상 이 수 미만에서 하나를 뽑는다 */
export const STAMP_KINDS = ART.length

/** 소인의 날짜 — 편지를 부친 날(오늘). 여행 날짜는 조건 칩에 있다 */
function today(): string {
  const d = new Date()
  return `${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`
}

export default function Stamp(p: {
  area: string | null
  /** 우표 그림(0 ~ STAMP_KINDS-1). 처음 일정표와 도착한 패널이 같은 그림을 쓰게 위에서 정해 내려 준다 */
  kind: number
  /** 우표가 붙었나. 아니면 빈 우표 자리(점선 틀)만 */
  affixed: boolean
  /** 소인이 찍혔나 */
  postmarked: boolean
  /** 소인을 지금 찍는 중 — 내리찍는 움직임을 한 번 보여 준다 */
  hit?: boolean
}) {
  return (
    <div className="stamp" aria-hidden="true">
      {p.affixed ? (
        <div className="stamp-paper" data-kind={p.kind}>
          <svg viewBox="0 0 40 34">{(ART[p.kind] ?? ART[0]!)()}</svg>
        </div>
      ) : (
        <div className="stamp-slot" />
      )}
      {p.postmarked && (
        <div className={`stamp-postmark${p.hit ? ' is-hit' : ''}`}>
          <span>{p.area ?? '旅鳥'}</span>
          <span>{today()}</span>
        </div>
      )}
    </div>
  )
}
