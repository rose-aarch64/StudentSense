import { writeSourcePreview } from "@/features/dashboard/chrome-prefs"
import { rememberTicks } from "@/features/sources/tree/remembered-ticks"
import {
  everySource,
  onlyDocuments,
} from "@/features/sources/tree/scope-state"

import type { TodayAction } from "./api"

/**
 * Saves what each action asks into the per-workspace storage the dashboard
 * reads when it mounts, so nothing waits on a mount; returns the workspace to
 * show, the last action's, or null when there was nothing to do.
 */
export function applyActions(actions: TodayAction[]): number | null {
  for (const action of actions) {
    if (action.action === "select_sources") {
      rememberTicks(
        action.workspace_id,
        action.all ? everySource(true) : onlyDocuments(action.document_ids)
      )
    } else if (action.action === "open_document") {
      writeSourcePreview(action.workspace_id, action.document_ids[0] ?? null)
    }
  }
  return actions.at(-1)?.workspace_id ?? null
}
