// 설계: notes/itinerary-sheet.md
// 달력 쪽지의 내용. 처음 열 때 따로 불러온다(DateField 의 lazy) —
// react-day-picker + date-fns 한국어 로케일이 첫 화면 JS 를 약 76KB 늘렸다
import { DayPicker } from 'react-day-picker'
import { ko } from 'react-day-picker/locale'
import 'react-day-picker/style.css'

interface Props {
  today: Date
  suggested: Date
  selected: Date | undefined
  onPick(d: Date | undefined): void
}

export default function DateSlip(p: Props) {
  return (
    <DayPicker
      mode="single"
      locale={ko}
      weekStartsOn={1}
      autoFocus
      selected={p.selected}
      defaultMonth={p.selected ?? p.suggested}
      startMonth={p.today}
      disabled={{ before: p.today }}
      modifiers={{ suggested: p.suggested }}
      modifiersClassNames={{ suggested: 'suggested' }}
      onSelect={p.onPick}
    />
  )
}
