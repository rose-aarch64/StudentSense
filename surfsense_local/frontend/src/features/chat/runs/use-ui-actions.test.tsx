import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, renderHook } from "@testing-library/react"

import { parseNumberedSseStream } from "../sse"
import { beginRun, pump, resetChatRuns } from "./run-store"
import { useUiActions } from "./use-ui-actions"

const THREAD = 7

/** A run whose stream the test writes by hand, so it can repeat a frame number. */
function run(threadId = THREAD) {
  let controller!: ReadableStreamDefaultController<Uint8Array>
  const stream = new ReadableStream<Uint8Array>({
    start: (opened) => {
      controller = opened
    },
  })
  beginRun(threadId, { workspaceId: 1 })
  const pumping = pump(threadId, parseNumberedSseStream(stream))
  return {
    send(seq: number, event: object) {
      controller.enqueue(
        new TextEncoder().encode(
          `id: ${seq}\ndata: ${JSON.stringify(event)}\n\n`
        )
      )
    },
    // The stream drops: no `done` frame, as on a network error or a sleep.
    async drop() {
      controller.close()
      await pumping
    },
  }
}

const open = (token = "run-a") => ({
  type: "ui-action",
  run: token,
  action: "open_document",
  document_id: 5,
})
const settle = () => new Promise((resolve) => setTimeout(resolve, 20))

afterEach(() => {
  cleanup()
  resetChatRuns()
})

describe("useUiActions", () => {
  it("opens a document the model asked for, in the open thread", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const stream = run()

    stream.send(1, open())
    await settle()

    expect(handlers.open).toHaveBeenCalledWith(5)
    await stream.drop()
  })

  it("takes the page where the Today chat asked, once, with every step", async () => {
    const handlers = { open: vi.fn(), select: vi.fn(), goTo: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const stream = run()
    const steps = [
      {
        action: "switch_workspace",
        workspace_id: 2,
        workspace_name: "Bio",
        document_ids: [],
        all: false,
        title: null,
      },
      {
        action: "open_document",
        workspace_id: 2,
        workspace_name: "Bio",
        document_ids: [9],
        all: false,
        title: "Lecture 9",
      },
    ]

    stream.send(1, {
      type: "ui-action",
      run: "run-a",
      action: "go_to_workspace",
      steps,
    })
    await settle()

    expect(handlers.goTo).toHaveBeenCalledTimes(1)
    expect(handlers.goTo).toHaveBeenCalledWith(steps)
    expect(handlers.open).not.toHaveBeenCalled()
    await stream.drop()
  })

  it("ignores another thread's frames", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(8, handlers))
    const stream = run()

    stream.send(1, open())
    await settle()

    expect(handlers.open).not.toHaveBeenCalled()
    await stream.drop()
  })

  it("acts once on a frame number it has already seen", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const stream = run()

    stream.send(1, open())
    stream.send(1, open())
    await settle()

    expect(handlers.open).toHaveBeenCalledTimes(1)
    await stream.drop()
  })

  it("does not repeat a frame when a dropped stream is followed again from the start", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const first = run()
    first.send(1, open("run-a"))
    await settle()
    await first.drop()

    const replay = run()
    replay.send(1, open("run-a"))
    await settle()

    expect(handlers.open).toHaveBeenCalledTimes(1)
    await replay.drop()
  })

  it("acts on the first frame of the next run, whose numbers start again", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const first = run()
    first.send(1, open("run-a"))
    await settle()
    await first.drop()

    const next = run()
    next.send(1, open("run-b"))
    await settle()

    expect(handlers.open).toHaveBeenCalledTimes(2)
    await next.drop()
  })

  it("passes the ticks the model chose", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const stream = run()

    stream.send(1, {
      type: "ui-action",
      run: "run-a",
      action: "select_sources",
      all: false,
      document_ids: [2, 3],
    })
    await settle()

    expect(handlers.select).toHaveBeenCalledWith(false, [2, 3], false, [])
    await stream.drop()
  })

  it("tells the page to add when the model adds", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const stream = run()

    stream.send(1, {
      type: "ui-action",
      run: "run-a",
      action: "select_sources",
      all: false,
      add: true,
      document_ids: [7],
    })
    await settle()

    expect(handlers.select).toHaveBeenCalledWith(false, [7], true, [])
    await stream.drop()
  })

  it("passes the folders the model ticked", async () => {
    const handlers = { open: vi.fn(), select: vi.fn() }
    renderHook(() => useUiActions(THREAD, handlers))
    const stream = run()

    stream.send(1, {
      type: "ui-action",
      run: "run-a",
      action: "select_sources",
      all: false,
      document_ids: [],
      folder_ids: [4],
    })
    await settle()

    expect(handlers.select).toHaveBeenCalledWith(false, [], false, [4])
    await stream.drop()
  })
})
