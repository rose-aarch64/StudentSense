import { useEffect, useRef } from "react"

import { useStableCallback } from "@/hooks/use-stable-callback"

import type { TodayAction } from "@/features/today/api"

import type { UiAction } from "../sse"
import { onRunFrame } from "./run-store"

type UiActionHandlers = {
  open: (documentId: number) => void
  select: (
    all: boolean,
    documentIds: number[],
    add: boolean,
    folderIds: number[]
  ) => void
  // Only the Today chat's page has one: the other chats never get the frame.
  goTo?: (steps: TodayAction[]) => void
}

/**
 * Does what the open thread's agent asks of the page. A stream that drops is
 * followed again from frame 1, so a frame is acted on once per reply: by its
 * number within the reply its `run` names, since numbers start again with each.
 */
export function useUiActions(
  threadId: number | null,
  handlers: UiActionHandlers
): void {
  const handle = useStableCallback((action: UiAction) => {
    if (action.action === "open_document") handlers.open(action.document_id)
    else if (action.action === "go_to_workspace") handlers.goTo?.(action.steps)
    else
      handlers.select(
        action.all,
        action.document_ids,
        action.add === true,
        action.folder_ids ?? []
      )
  })
  const actedOn = useRef(new Map<number, { run: string; seq: number }>())

  useEffect(
    () =>
      onRunFrame((frameThread, event, seq) => {
        if (event.type !== "ui-action" || frameThread !== threadId) return
        if (seq !== null) {
          const last = actedOn.current.get(frameThread)
          if (last?.run === event.run && seq <= last.seq) return
          actedOn.current.set(frameThread, { run: event.run, seq })
        }
        handle(event)
      }),
    [threadId, handle]
  )
}
