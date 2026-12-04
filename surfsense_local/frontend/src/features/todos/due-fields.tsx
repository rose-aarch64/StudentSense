import { Input } from "@/components/ui/input"
import { intl } from "@/i18n/intl"

/** What a day with no time picked is due by: the end of it. */
export const END_OF_DAY = "23:59"

function pad(n: number): string {
  return String(n).padStart(2, "0")
}

/** The day a due moment falls on, on the user's clock, as a date box reads it. */
export function dayOf(dueAt: string | null): string {
  if (!dueAt) return ""
  const due = new Date(dueAt)
  return `${due.getFullYear()}-${pad(due.getMonth() + 1)}-${pad(due.getDate())}`
}

/** The time of day of a due moment, on the user's clock, as a time box reads it. */
export function timeOf(dueAt: string | null): string {
  if (!dueAt) return END_OF_DAY
  const due = new Date(dueAt)
  return `${pad(due.getHours())}:${pad(due.getMinutes())}`
}

/** A picked day and time as the moment the API takes; no day is no due moment. */
export function dueAt(day: string, time: string): string | null {
  return day ? new Date(`${day}T${time || END_OF_DAY}:00`).toISOString() : null
}

/** The date box and, beside it, the time box, which waits for a day. */
export function DueFields({
  day,
  time,
  onDay,
  onTime,
}: {
  day: string
  time: string
  onDay: (day: string) => void
  onTime: (time: string) => void
}) {
  return (
    <>
      <Input
        type="date"
        className="w-40 shrink-0"
        value={day}
        onChange={(event) => onDay(event.target.value)}
        aria-label={intl.formatMessage({
          id: "todos_add_due_aria",
          defaultMessage: "Due date",
        })}
      />
      <Input
        type="time"
        className="w-28 shrink-0"
        value={time}
        disabled={!day}
        onChange={(event) => onTime(event.target.value)}
        aria-label={intl.formatMessage({
          id: "todos_due_time_aria",
          defaultMessage: "Due time",
        })}
      />
    </>
  )
}
