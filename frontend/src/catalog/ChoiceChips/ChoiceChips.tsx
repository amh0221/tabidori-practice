import { useState } from 'react'

export default function ChoiceChips(p: {
  question: string
  options: string[]
  onChoose: (value: string) => void
}) {
  const [picked, setPicked] = useState<string | null>(null)
  return (
    <fieldset className="part-chips">
      <legend>{p.question}</legend>
      {p.options.map((o) => (
        <button
          key={o}
          type="button"
          className="part-button"
          aria-pressed={picked === o}
          onClick={() => {
            setPicked(o)
            p.onChoose(o)
          }}
        >
          {o}
        </button>
      ))}
    </fieldset>
  )
}
