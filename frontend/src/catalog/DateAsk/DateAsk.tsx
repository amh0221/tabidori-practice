import { useId, useState } from 'react'
import DateField from '../../ui/date/DateField'

export default function DateAsk(p: { question: string; onPick: (iso: string) => void }) {
  const [value, setValue] = useState<string | null>(null)
  const questionId = useId()
  return (
    <div className="part-date">
      <span id={questionId}>{p.question}</span>
      <DateField
        value={value}
        disabled={false}
        labelledBy={questionId}
        onChange={(iso) => {
          setValue(iso)
          if (iso) p.onPick(iso)
        }}
      />
    </div>
  )
}
