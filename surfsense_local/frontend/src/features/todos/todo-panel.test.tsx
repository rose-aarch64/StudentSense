import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { cleanup, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { readTodoPanelOpen } from "@/features/dashboard/chrome-prefs"
import { render } from "@/test-utils"

import { sentBody, stubTodos, task } from "./test-board"
import { TodoPanel } from "./todo-panel"

beforeEach(() => localStorage.clear())

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe("the to-do panel", () => {
  it("shows the add box and the open tasks under a To-do heading", async () => {
    stubTodos([task()])

    render(<TodoPanel />)

    expect(screen.getByRole("heading", { name: "To-do" })).toBeTruthy()
    expect(screen.getByPlaceholderText("Add a task")).toBeTruthy()
    expect(
      await screen.findByRole("checkbox", { name: "Read ch. 4" })
    ).toBeTruthy()
  })

  it("ticks a task off in place", async () => {
    const fetches = stubTodos([task()])
    render(<TodoPanel />)

    await userEvent
      .setup()
      .click(await screen.findByRole("checkbox", { name: "Read ch. 4" }))

    await waitFor(() =>
      expect(sentBody(fetches, "PATCH")).toEqual({ done: true })
    )
  })

  it("collapses to its heading and remembers it", async () => {
    stubTodos([task()])
    const user = userEvent.setup()
    render(<TodoPanel />)
    await screen.findByRole("checkbox", { name: "Read ch. 4" })

    await user.click(screen.getByRole("button", { name: "Collapse to-do" }))

    expect(screen.queryByRole("checkbox", { name: "Read ch. 4" })).toBeNull()
    expect(screen.queryByPlaceholderText("Add a task")).toBeNull()
    expect(screen.getByRole("heading", { name: "To-do" })).toBeTruthy()
    expect(readTodoPanelOpen()).toBe(false)

    cleanup()
    render(<TodoPanel />)

    expect(screen.getByRole("button", { name: "Expand to-do" })).toBeTruthy()
    expect(screen.queryByPlaceholderText("Add a task")).toBeNull()
  })

  it("leaves the heading line's last place to the toggle, which the corner toggle sits over", () => {
    stubTodos([])

    render(
      <TodoPanel toggle={<button type="button">Hide right panel</button>} />
    )

    const collapse = screen.getByRole("button", { name: "Collapse to-do" })
    const toggle = screen.getByRole("button", { name: "Hide right panel" })
    expect(
      collapse.compareDocumentPosition(toggle) &
        Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy()
  })

  it("puts the toggle on its heading line", () => {
    stubTodos([])

    render(
      <TodoPanel toggle={<button type="button">Hide right panel</button>} />
    )

    expect(
      screen
        .getByRole("heading", { name: "To-do" })
        .parentElement?.contains(
          screen.getByRole("button", { name: "Hide right panel" })
        )
    ).toBe(true)
  })
})
