import { afterEach, describe, expect, it } from "vitest"

import { readSourcePreview } from "@/features/dashboard/chrome-prefs"
import { readRememberedTicks } from "@/features/sources/tree/remembered-ticks"

import type { TodayAction } from "./api"
import { applyActions } from "./apply-actions"

const act = (over: Partial<TodayAction>): TodayAction => ({
  action: "open_document",
  workspace_id: 1,
  workspace_name: "Bio",
  document_ids: [],
  all: false,
  title: null,
  ...over,
})

afterEach(() => localStorage.clear())

describe("applyActions", () => {
  it("select_sources writes the workspace's ticks", () => {
    applyActions([
      act({ action: "select_sources", workspace_id: 2, document_ids: [10, 11] }),
    ])

    const marks = readRememberedTicks(2)
    expect(marks.all).toBe(false)
    expect([...marks.documents.keys()]).toEqual([10, 11])
  })

  it("select all ticks every source", () => {
    applyActions([act({ action: "select_sources", workspace_id: 2, all: true })])

    expect(readRememberedTicks(2).all).toBe(true)
  })

  it("open_document remembers the preview for its workspace", () => {
    applyActions([act({ workspace_id: 3, document_ids: [42] })])

    expect(readSourcePreview(3)).toBe(42)
  })

  it("the last action's workspace is the one to switch to", () => {
    const target = applyActions([
      act({ action: "switch_workspace", workspace_id: 1 }),
      act({ action: "switch_workspace", workspace_id: 4 }),
    ])

    expect(target).toBe(4)
  })

  it("no actions switch nothing", () => {
    expect(applyActions([])).toBeNull()
  })

  it("ticks are saved for a workspace other than the one switched to", () => {
    const target = applyActions([
      act({ action: "select_sources", workspace_id: 2, document_ids: [10] }),
      act({ workspace_id: 3, document_ids: [42] }),
    ])

    expect(target).toBe(3)
    expect([...readRememberedTicks(2).documents.keys()]).toEqual([10])
  })
})
