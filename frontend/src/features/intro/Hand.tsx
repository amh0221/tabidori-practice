// 1인칭으로 종이새를 던지는 손. 종이새와 같은 크림색 선화 (실사 손은 화풍이 부딪힘 — 6-25절 3번)
export default function Hand() {
  return (
    <div className="hand-drop" aria-hidden="true">
      <svg className="hand-svg" viewBox="0 0 200 260">
        <path d="M48 262 L60 188 L140 188 L152 262 Z" className="sleeve" />
        <path
          d="M66 192 C58 160 60 130 74 112 C84 98 100 92 112 96 L130 102 C142 106 146 120 140 132 C150 136 152 150 144 158 C150 164 148 178 138 182 L136 192 Z"
          className="skin"
        />
        <path
          d="M112 98 C114 80 116 62 112 48 C110 40 100 40 99 48 C101 62 100 80 97 96"
          className="skin"
        />
        <path
          d="M76 112 C70 92 78 70 92 62 C100 58 106 64 103 72 C99 86 96 96 99 106"
          className="skin"
        />
      </svg>
    </div>
  )
}
