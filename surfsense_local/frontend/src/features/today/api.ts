import type { Workspace } from "@/features/workspaces/api"
import { requestJson } from "@/lib/api"

// The backend's /today route, as `modules/today/schemas.py` returns it.

/** What the page does on screen, the server having resolved the names to ids. */
export type TodayAction = {
  action: "switch_workspace" | "select_sources" | "open_document"
  workspace_id: number
  workspace_name: string
  document_ids: number[]
  all: boolean
  title: string | null
}

/** The time on the user's clock with its offset, such as 2026-11-24T09:30:00-05:00. */
export function localIsoNow(at = new Date()): string {
  const pad = (n: number) => String(Math.trunc(Math.abs(n))).padStart(2, "0")
  const offset = -at.getTimezoneOffset()
  const sign = offset < 0 ? "-" : "+"
  const date = `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`
  const time = `${pad(at.getHours())}:${pad(at.getMinutes())}:${pad(at.getSeconds())}`
  return `${date}T${time}${sign}${pad(offset / 60)}:${pad(offset % 60)}`
}

/** The hidden workspace the Today chat's thread lives in, made on first use. */
export function getTodayWorkspace(signal?: AbortSignal): Promise<Workspace> {
  return requestJson<Workspace>("/today/workspace", { signal })
}

/** The day as text: what is overdue, due today and coming. */
export function fetchDay(signal?: AbortSignal): Promise<{ text: string }> {
  return requestJson<{ text: string }>(
    `/today/day?now=${encodeURIComponent(localIsoNow())}`,
    { signal }
  )
}
