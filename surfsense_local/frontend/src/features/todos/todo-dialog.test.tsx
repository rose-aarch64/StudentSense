import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { render } from "@/test-utils"

import { TodoDialog } from "./todo-dialog"
import { sentBodies, sentBody, stubTodos, task } from "./test-board"

function renderDialog() {
  return render(<TodoDialog open onOpenChange={() => {}} />)
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

/** A matchMedia that answers true for the compact query while `compact` holds. */
function stubMedia(compact: boolean) {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: vi.fn((query: string) => ({
      media: query,
      matches: compact && query === "(max-width: 1023px)",
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  })
}

describe("to-do dialog", () => {
  it("fills the screen when the layout is compact", async () => {
    stubMedia(true)
    stubTodos([])

    renderDialog()

    const dialog = await screen.findByRole("dialog", { name: "To-do" })
    expect(dialog.className).toContain("h-dvh")
    expect(dialog.className).toContain("w-screen")
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      value: undefined,
    })
  })

  it("keeps its card size when it is not compact", async () => {
    stubMedia(false)
    stubTodos([])

    renderDialog()

    const dialog = await screen.findByRole("dialog", { name: "To-do" })
    expect(dialog.className).toContain("sm:max-w-md")
    expect(dialog.className).not.toContain("h-dvh")
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      value: undefined,
    })
  })

  it("lists the tasks the backend returns", async () => {
    stubTodos([
      task({ id: 1, title: "Read ch. 4" }),
      task({ id: 2, title: "Lab 1 report" }),
    ])
    // Undated tasks are listed as they come.

    renderDialog()

    expect(await screen.findByText("Read ch. 4")).toBeTruthy()
    expect(screen.getByText("Lab 1 report")).toBeTruthy()
  })

  it("says so when there is nothing to do", async () => {
    stubTodos([])

    renderDialog()

    expect(await screen.findByText("Nothing to do")).toBeTruthy()
  })

  it("adds a task from the box and shows it", async () => {
    const fetches = stubTodos([])
    const user = userEvent.setup()
    renderDialog()

    await user.type(
      await screen.findByPlaceholderText("Add a task"),
      "Buy lab goggles"
    )
    await user.click(screen.getByRole("button", { name: "Add" }))

    expect(await screen.findByText("Buy lab goggles")).toBeTruthy()
    expect(sentBody(fetches, "POST")).toEqual({ title: "Buy lab goggles" })
  })

  it("checks a task off and lets it be unchecked again", async () => {
    const fetches = stubTodos([task({ id: 1, title: "Read ch. 4" })])
    const user = userEvent.setup()
    renderDialog()

    await user.click(
      await screen.findByRole("checkbox", { name: "Read ch. 4" })
    )

    // A finished task moves to Done, which stays closed until opened.
    await user.click(await screen.findByRole("button", { name: /Done/ }))
    expect(
      screen
        .getByRole("checkbox", { name: "Read ch. 4" })
        .getAttribute("aria-checked")
    ).toBe("true")

    await user.click(screen.getByRole("checkbox", { name: "Read ch. 4" }))

    await waitFor(() =>
      expect(sentBodies(fetches, "PATCH")).toEqual([
        { done: true },
        { done: false },
      ])
    )
  })

  it("never hands fetch anything but a real AbortSignal as a signal", async () => {
    // A browser's fetch throws on any other value, which a stub would not.
    const fetches = stubTodos([task({ id: 1, title: "Read ch. 4" })])
    const user = userEvent.setup()
    renderDialog()

    await user.type(
      await screen.findByPlaceholderText("Add a task"),
      "Buy lab goggles"
    )
    await user.click(screen.getByRole("button", { name: "Add" }))
    await screen.findByText("Buy lab goggles")
    await user.click(screen.getByRole("button", { name: "Delete Read ch. 4" }))
    await waitFor(() => expect(screen.queryByText("Read ch. 4")).toBeNull())

    const mutations = fetches.mock.calls.filter(
      ([, init]) => init?.method === "POST" || init?.method === "DELETE"
    )
    expect(mutations).toHaveLength(2)
    for (const [, init] of mutations) {
      expect(init?.signal == null || init.signal instanceof AbortSignal).toBe(
        true
      )
    }
  })

  it("deletes a task from its row", async () => {
    const fetches = stubTodos([
      task({ id: 1, title: "Read ch. 4" }),
      task({ id: 2, title: "Lab 1 report" }),
    ])
    const user = userEvent.setup()
    renderDialog()

    await user.click(
      await screen.findByRole("button", { name: "Delete Read ch. 4" })
    )

    await waitFor(() => expect(screen.queryByText("Read ch. 4")).toBeNull())
    expect(screen.getByText("Lab 1 report")).toBeTruthy()
    expect(
      fetches.mock.calls.some(
        ([url, init]) => url === "/todos/1" && init?.method === "DELETE"
      )
    ).toBe(true)
  })

  it("sends the due date picked, as the end of that day on the user's clock", async () => {
    const fetches = stubTodos([])
    const user = userEvent.setup()
    renderDialog()

    await user.type(
      await screen.findByPlaceholderText("Add a task"),
      "Lab 1 report"
    )
    fireEvent.change(screen.getByLabelText("Due date"), {
      target: { value: "2026-12-01" },
    })
    await user.click(screen.getByRole("button", { name: "Add" }))

    await screen.findByText("Lab 1 report")
    const due = new Date(sentBody(fetches, "POST").due_at)
    expect([due.getFullYear(), due.getMonth() + 1, due.getDate()]).toEqual([
      2026, 12, 1,
    ])
    expect([due.getHours(), due.getMinutes()]).toEqual([23, 59])
  })

  it("starts the due time at 11:59 PM and sends the time picked", async () => {
    const fetches = stubTodos([])
    const user = userEvent.setup()
    renderDialog()

    await user.type(await screen.findByPlaceholderText("Add a task"), "Quiz")
    expect((screen.getByLabelText("Due time") as HTMLInputElement).value).toBe(
      "23:59"
    )
    fireEvent.change(screen.getByLabelText("Due date"), {
      target: { value: "2026-12-01" },
    })
    fireEvent.change(screen.getByLabelText("Due time"), {
      target: { value: "09:30" },
    })
    await user.click(screen.getByRole("button", { name: "Add" }))

    await screen.findByText("Quiz")
    const due = new Date(sentBody(fetches, "POST").due_at)
    expect([due.getDate(), due.getHours(), due.getMinutes()]).toEqual([1, 9, 30])
  })

  it("shows a due time that is not the 11:59 PM default, and only that", async () => {
    stubTodos([
      task({ id: 1, title: "Lab", due_at: new Date(2026, 11, 1, 14, 0).toISOString() }),
      task({ id: 2, title: "Essay", due_at: new Date(2026, 11, 2, 23, 59).toISOString() }),
    ])
    renderDialog()

    await screen.findByText("Lab")

    expect(screen.getAllByText(/2:00\s?PM/)).toHaveLength(1)
    expect(screen.queryByText(/11:59\s?PM/)).toBeNull()
  })

  it("edits a task's due time and leaves it alone when untouched", async () => {
    const fetches = stubTodos([
      task({ id: 1, title: "Lab", due_at: new Date(2026, 11, 1, 14, 0).toISOString() }),
    ])
    const user = userEvent.setup()
    renderDialog()

    await user.click(await screen.findByRole("button", { name: "Edit Lab" }))
    // The add form sits behind the edit dialog, so the dialog's box is the last.
    const time = screen.getAllByLabelText("Due time").at(-1) as HTMLInputElement
    expect(time.value).toBe("14:00")
    fireEvent.change(time, { target: { value: "08:15" } })
    await user.click(screen.getByRole("button", { name: "Save" }))

    await waitFor(() => expect(sentBody(fetches, "PATCH")).toBeTruthy())
    const due = new Date(sentBody(fetches, "PATCH").due_at)
    expect([due.getDate(), due.getHours(), due.getMinutes()]).toEqual([1, 8, 15])
  })
})

describe("to-do dialog and old tasks", () => {
  const daysAgo = (days: number) =>
    new Date(Date.now() - days * 86_400_000).toISOString()

  it("hides tasks due long ago until asked", async () => {
    stubTodos([
      task({ id: 1, title: "Read ch. 4", due_at: daysAgo(-3) }),
      task({ id: 2, title: "Orientation quiz", due_at: daysAgo(800) }),
      task({ id: 3, title: "Undated task" }),
    ])
    const user = userEvent.setup()
    renderDialog()

    expect(await screen.findByText("Read ch. 4")).toBeTruthy()
    expect(screen.getByText("Undated task")).toBeTruthy()
    expect(screen.queryByText("Orientation quiz")).toBeNull()

    await user.click(screen.getByRole("button", { name: "Show 1 older" }))

    expect(screen.getByText("Orientation quiz")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Hide older" })).toBeTruthy()
  })

  it("sets aside, and does not offer to delete, what is long overdue", async () => {
    const fetches = stubTodos([
      task({ id: 2, title: "Orientation quiz", due_at: daysAgo(800) }),
    ])
    renderDialog()

    await screen.findByRole("button", { name: "Show 1 older" })

    expect(
      fetches.mock.calls.some(([, init]) => init?.method === "DELETE")
    ).toBe(false)
  })
})

describe("to-do dialog sections", () => {
  const daysAgo = (days: number) =>
    new Date(Date.now() - days * 86_400_000).toISOString()

  it("names each section and hides the empty ones", async () => {
    stubTodos([
      task({ id: 1, title: "Missed quiz", due_at: daysAgo(2) }),
      task({ id: 2, title: "Lab tonight", due_at: daysAgo(-0.1) }),
      task({ id: 3, title: "Someday" }),
    ])
    renderDialog()

    expect(await screen.findByText("Lab tonight")).toBeTruthy()

    expect(screen.getByRole("button", { name: /Overdue/ })).toBeTruthy()
    expect(screen.getByRole("heading", { name: "This week" })).toBeTruthy()
    expect(screen.getByRole("heading", { name: "No due date" })).toBeTruthy()
    expect(screen.queryByRole("heading", { name: "Next week" })).toBeNull()
    expect(screen.queryByRole("button", { name: /Done/ })).toBeNull()
  })

  it("marks today in this week, and opens Overdue but not Done", async () => {
    stubTodos([
      task({ id: 1, title: "Missed quiz", due_at: daysAgo(2) }),
      task({ id: 2, title: "Finished essay", done: true, done_at: daysAgo(1) }),
    ])
    const user = userEvent.setup()
    renderDialog()

    expect(await screen.findByText("Missed quiz")).toBeTruthy()
    expect(screen.getByText("Today")).toBeTruthy()
    expect(screen.queryByText("Finished essay")).toBeNull()

    await user.click(screen.getByRole("button", { name: /Done/ }))

    expect(screen.getByText("Finished essay")).toBeTruthy()
  })

  it("adds a task with a subject, priority and description", async () => {
    const fetches = stubTodos([])
    const user = userEvent.setup()
    renderDialog()

    await user.type(await screen.findByPlaceholderText("Add a task"), "Essay")
    await user.type(
      screen.getByRole("combobox", { name: "Subject" }),
      "World/Peace in the pacific"
    )
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Priority" }),
      "high"
    )
    await user.type(
      screen.getByRole("textbox", { name: "Description" }),
      "Read ch. 4 first"
    )
    await user.click(screen.getByRole("button", { name: "Add" }))

    await screen.findByText("Essay")
    expect(sentBody(fetches, "POST")).toEqual({
      title: "Essay",
      subject: "World/Peace in the pacific",
      priority: "high",
      description: "Read ch. 4 first",
    })
  })

  it("leaves a blank subject and the default priority out of the request", async () => {
    const fetches = stubTodos([])
    const user = userEvent.setup()
    renderDialog()

    await user.type(await screen.findByPlaceholderText("Add a task"), "Quiz")
    await user.type(screen.getByRole("combobox", { name: "Subject" }), "   ")
    await user.click(screen.getByRole("button", { name: "Add" }))

    await screen.findByText("Quiz")
    expect(sentBody(fetches, "POST")).toEqual({ title: "Quiz" })
  })

  it("shows a task's subject, its high-priority mark and a truncated description", async () => {
    stubTodos([
      task({
        id: 1,
        title: "Essay",
        subject: "World/Peace in the pacific",
        priority: "high",
        description: "A very long note ".repeat(40),
      }),
    ])
    renderDialog()

    expect(await screen.findByText("World/Peace in the pacific")).toBeTruthy()
    expect(screen.getByText("High priority")).toBeTruthy()
    expect(
      screen.getByText(/A very long note/).className
    ).toContain("truncate")
  })

  it("keeps a long subject from pushing the title out of its row", async () => {
    stubTodos([
      task({
        id: 1,
        title: "Short Assignment",
        subject: "2026/FA War/Peac/Pacific (HIST 3301)/Short Assignments",
        description: "Complete this lab",
        due_at: "2026-11-30T05:00:00Z",
      }),
    ])
    renderDialog()

    const title = await screen.findByText("Short Assignment")
    const subject = screen.getByText(/2026\/FA War/)
    // The title takes the room the row has; the subject and the note give way.
    expect(title.className).toContain("truncate")
    expect(title.className).toContain("min-w-0")
    expect(subject.className).toContain("truncate")
    expect(subject.className).toContain("max-w-full")
    // The subject sits on its own line under the title, not beside it.
    expect(subject.parentElement).not.toBe(title.parentElement)
  })

  it("edits a task from its row and saves the changes", async () => {
    const fetches = stubTodos([
      task({ id: 1, title: "Essay", subject: "Bio", description: "full text" }),
    ])
    const user = userEvent.setup()
    renderDialog()

    await user.click(await screen.findByRole("button", { name: "Edit Essay" }))
    const subject = screen.getByRole("combobox", { name: "Subject" })
    expect((screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement).value).toBe("full text")
    await user.clear(subject)
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Priority" }),
      "low"
    )
    await user.click(screen.getByRole("button", { name: "Save" }))

    await waitFor(() =>
      expect(sentBody(fetches, "PATCH")).toEqual({
        title: "Essay",
        due_at: null,
        subject: null,
        priority: "low",
        description: "full text",
      })
    )
  })
})
