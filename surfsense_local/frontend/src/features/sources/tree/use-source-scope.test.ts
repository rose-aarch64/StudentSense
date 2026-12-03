import { afterEach, describe, expect, it } from "vitest"
import { act, renderHook } from "@testing-library/react"

import type { WorkspaceDocument } from "../api"
import { readRememberedTicks } from "./remembered-ticks"
import { indexSources } from "./source-index"
import { useSourceScope } from "./use-source-scope"

function source(id: number, folderId: number | null): WorkspaceDocument {
  return {
    id,
    title: `source ${id}`,
    document_type: "FILE",
    mime_type: null,
    status: "ready",
    error_message: null,
    created_at: "2026-10-04T00:00:00Z",
    updated_at: "2026-10-04T00:00:00Z",
    folder_id: folderId,
  }
}

// The Library (1) holds source 10 and Research (2), which holds source 20.
const DOCUMENTS = [source(10, 1), source(20, 2)]
const index = indexSources(
  [
    { id: 1, parent_id: null, name: "Library" },
    { id: 2, parent_id: 1, name: "Research" },
  ],
  DOCUMENTS
)

function scopeFor(workspaceId: number) {
  return renderHook(
    ({ workspaceId }) => useSourceScope(workspaceId, index, DOCUMENTS),
    { initialProps: { workspaceId } }
  )
}

afterEach(() => localStorage.clear())

describe("useSourceScope", () => {
  it("starts with no source ticked, which searches every source", () => {
    const { result } = scopeFor(1)

    expect(result.current.includedDocumentIds).toEqual([])
    expect(result.current.searchesAll).toBe(true)
    expect(result.current.scope.all).toBe(true)
  })

  it("narrows to what is ticked, and opens up again when nothing is", () => {
    const { result } = scopeFor(1)

    act(() => result.current.setFolderIncluded(2, true))

    expect(result.current.searchesAll).toBe(false)
    expect(result.current.scope.all).toBe(false)
    expect(result.current.scope.folder_ids).toEqual([2])

    act(() => result.current.setFolderIncluded(2, false))

    expect(result.current.searchesAll).toBe(true)
    expect(result.current.scope.all).toBe(true)
  })

  it("keeps a workspace's ticks when the app opens again", () => {
    const first = scopeFor(1)
    act(() => first.result.current.setFolderIncluded(2, true))
    first.unmount()

    const reopened = scopeFor(1)

    expect(reopened.result.current.includedDocumentIds).toEqual([20])
    expect(reopened.result.current.scope.folder_ids).toEqual([2])
  })

  it("keeps each workspace's ticks to itself", () => {
    const { result, rerender } = scopeFor(1)
    act(() => result.current.setDocumentIncluded(10, true))

    rerender({ workspaceId: 2 })
    expect(result.current.includedDocumentIds).toEqual([])

    rerender({ workspaceId: 1 })
    expect(result.current.includedDocumentIds).toEqual([10])
  })

  it("selectDocuments replaces the ticks, and they are remembered", () => {
    const { result } = scopeFor(1)

    act(() => result.current.selectDocuments(false, [20]))

    expect(result.current.includedDocumentIds).toEqual([20])
    expect(readRememberedTicks(1).documents.get(20)).toBe(true)
  })

  it("selectDocuments with add keeps what was ticked, folders included", () => {
    const { result } = scopeFor(1)
    act(() => result.current.setFolderIncluded(2, true))

    act(() => result.current.selectDocuments(false, [10], true))

    expect(result.current.includedDocumentIds).toEqual([10, 20])
    expect(result.current.scope.folder_ids).toEqual([2])
  })

  it("selectDocuments with add ticks a source again that was unticked in a ticked folder", () => {
    const { result } = scopeFor(1)
    act(() => result.current.setFolderIncluded(2, true))
    act(() => result.current.setDocumentIncluded(20, false))

    act(() => result.current.selectDocuments(false, [20], true))

    expect(result.current.includedDocumentIds).toEqual([20])
    expect(result.current.scope.folder_ids).toEqual([2])
  })

  it("selectDocuments with folders ticks the folder, which keeps following its files", () => {
    const { result } = scopeFor(1)
    act(() => result.current.setDocumentIncluded(10, true))

    act(() => result.current.selectDocuments(false, [], false, [2]))

    expect(result.current.scope.folder_ids).toEqual([2])
    expect(result.current.includedDocumentIds).toEqual([20])
    expect(readRememberedTicks(1).folders.get(2)).toBe(true)
  })

  it("selectDocuments with add and folders keeps what was ticked", () => {
    const { result } = scopeFor(1)
    act(() => result.current.setDocumentIncluded(10, true))

    act(() => result.current.selectDocuments(false, [], true, [2]))

    expect(result.current.includedDocumentIds).toEqual([10, 20])
    expect(result.current.scope.folder_ids).toEqual([2])
  })

  it("selectDocuments with add of a source already ticked changes nothing", () => {
    const { result } = scopeFor(1)
    act(() => result.current.setDocumentIncluded(10, true))

    act(() => result.current.selectDocuments(false, [10], true))

    expect(result.current.includedDocumentIds).toEqual([10])
  })

  it("selectDocuments with all ticks every source", () => {
    const { result } = scopeFor(1)

    act(() => result.current.selectDocuments(true, []))

    expect(result.current.includedDocumentIds).toEqual([10, 20])
  })

  it("starts with none ticked when the saved ticks are unreadable", () => {
    localStorage.setItem("surfsense:source-ticks:v1", "{not json")

    const { result } = scopeFor(1)

    expect(result.current.includedDocumentIds).toEqual([])
  })
})
