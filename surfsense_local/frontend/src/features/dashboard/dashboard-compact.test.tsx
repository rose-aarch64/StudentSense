import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { act, cleanup, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { TooltipProvider } from "@/components/ui/tooltip"
import { boardOf, task } from "@/features/todos/test-board"
import { render } from "@/test-utils"

import { DashboardPage } from "./dashboard-page"

const first = {
  id: 1,
  name: "My Workspace",
  created_at: "2026-09-05T00:00:00Z",
  updated_at: "2026-09-05T00:00:00Z",
}
const second = { ...first, id: 2, name: "Second Workspace" }

/** A matchMedia that answers true for the compact query while `compact` holds. */
function stubMedia(compact: boolean) {
  const listeners = new Set<() => void>()
  const state = { compact }
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: vi.fn((query: string) => ({
      media: query,
      get matches() {
        return state.compact && query === "(max-width: 1023px)"
      },
      addEventListener: (_type: string, listener: () => void) =>
        listeners.add(listener),
      removeEventListener: (_type: string, listener: () => void) =>
        listeners.delete(listener),
    })),
  })
  return {
    set(next: boolean) {
      state.compact = next
      for (const listener of [...listeners]) listener()
    },
  }
}

const TODOS = {
  today: "2026-11-25",
  overdue: [],
  this_week: [],
  next_week: [],
  in_two_weeks: [],
  future: [],
  undated: [],
  done: [],
  older: [],
}

function phoneServer() {
  return vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input)
    if (path === "/llm/providers") {
      return Response.json([
        { name: "llamacpp", healthy: true, can_download: true },
      ])
    }
    if (path.startsWith("/todos")) return Response.json(TODOS)
    if (path === "/workspace-folders") return Response.json([])
    if (path.includes("/chat/threads")) return Response.json([])
    if (path.includes("/documents?")) return Response.json([])
    return Response.json({ detail: "not found" }, { status: 404 })
  })
}

/** The phone's server plus one open task, "Read ch. 4". */
function todoServer() {
  const server = phoneServer()
  return vi.fn(async (input: RequestInfo | URL) => {
    if (String(input) === "/todos/board") {
      return Response.json(boardOf([task()]))
    }
    return server(input)
  })
}

/** The phone's server plus one ready artifact, "Report". */
function studioServer() {
  const server = phoneServer()
  const report = {
    id: 5,
    document_id: 105,
    format: "summary",
    generation: 1,
    title: "Report",
    status: "ready",
    error_message: null,
    created_at: "2026-09-05T00:00:00Z",
    updated_at: "2026-09-05T00:00:00Z",
    version: null,
    spec_kind: null,
    refinable: false,
    image_editable: false,
  }
  return vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input)
    if (path.endsWith("/studio/formats")) return Response.json([])
    if (path.endsWith("/artifacts")) return Response.json([report])
    return server(input)
  })
}

function page() {
  return render(
    <TooltipProvider>
      <DashboardPage
        initialProviderAvailable={true}
        selection={{
          model_type: "text_gen",
          provider: "llamacpp",
          connection_id: null,
          name: "llama3.2:1b",
          updated_at: "2026-09-05T00:00:00Z",
        }}
        initialWorkspaces={[first, second]}
        onModelSelected={vi.fn()}
      />
    </TooltipProvider>
  )
}

beforeEach(() => {
  localStorage.clear()
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  Object.defineProperty(HTMLElement.prototype, "scrollTo", {
    configurable: true,
    value: vi.fn(),
  })
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: vi.fn(),
  })
  vi.stubGlobal("surfsense", {
    apiUrl: "",
    platform: "darwin",
    openDocument: vi.fn(async () => ""),
    revealDocument: vi.fn(async () => ""),
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: undefined,
  })
})

describe("the dashboard on a phone", () => {
  it("shows the chat with a menu button and no rail beside it", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", phoneServer())

    page()

    await screen.findByRole("textbox", { name: "Message" })
    expect(screen.getByRole("button", { name: "Open menu" })).toBeTruthy()
    expect(screen.queryByRole("navigation", { name: "Workspaces" })).toBeNull()
  })

  it("opens the workspaces, chats and sources from the menu", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", phoneServer())
    page()
    await screen.findByRole("textbox", { name: "Message" })

    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Open menu" }))

    const menu = screen.getByRole("dialog", { name: "Menu" })
    expect(
      within(menu).getByRole("navigation", { name: "Workspaces" })
    ).toBeTruthy()
    expect(within(menu).getByRole("button", { name: "New chat" })).toBeTruthy()
    expect(within(menu).getByRole("button", { name: "Chats" })).toBeTruthy()
  })

  it("keeps the sources in a bar below the chat, not in the menu", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", phoneServer())
    const user = userEvent.setup()
    page()
    await screen.findByRole("textbox", { name: "Message" })

    await user.click(screen.getByRole("button", { name: "Open menu" }))
    const menu = screen.getByRole("dialog", { name: "Menu" })
    expect(within(menu).queryByLabelText("Workspace sources")).toBeNull()
    await user.click(within(menu).getByRole("button", { name: "Close menu" }))

    const bar = screen.getByRole("button", { name: "Sources (all)" })
    expect(bar.closest("[role=dialog]")).toBeNull()
    await user.click(bar)

    expect(screen.getByLabelText("Workspace sources")).toBeTruthy()
    expect(
      screen
        .getByRole("textbox", { name: "Message", hidden: true })
        .closest("[hidden]")
    ).not.toBeNull()
  })

  it("shows a source preview in the menu when one is opened from the list below the chat", async () => {
    stubMedia(true)
    const pdf = {
      id: 42,
      title: "report.pdf",
      document_type: "FILE",
      mime_type: "application/pdf",
      status: "pending",
      error_message: null,
      created_at: "2026-09-05T00:00:00Z",
      updated_at: "2026-09-05T00:00:00Z",
    }
    const server = phoneServer()
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const path = String(input)
        if (path.includes("/documents?")) return Response.json([pdf])
        if (path.endsWith("/documents/42/original")) {
          return new Response(new Uint8Array([37, 80, 68, 70, 45, 49, 46, 55]))
        }
        return server(input)
      })
    )
    const user = userEvent.setup()
    page()
    await screen.findByRole("textbox", { name: "Message" })
    await user.click(screen.getByRole("button", { name: /^Sources/ }))

    await user.click(await screen.findByRole("button", { name: "report.pdf" }))

    const menu = screen.getByRole("dialog", { name: "Menu" })
    expect(
      await within(menu).findByRole("complementary", {
        name: "Source preview",
      })
    ).toBeTruthy()

    await user.click(
      within(menu).getByRole("button", { name: "Close source preview" })
    )

    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull()
  })

  it("switches workspace from the menu and closes it", async () => {
    stubMedia(true)
    const fetchMock = phoneServer()
    vi.stubGlobal("fetch", fetchMock)
    const user = userEvent.setup()
    page()
    await screen.findByRole("textbox", { name: "Message" })
    await user.click(screen.getByRole("button", { name: "Open menu" }))

    await user.click(
      within(screen.getByRole("dialog", { name: "Menu" })).getByRole("button", {
        name: "Second Workspace",
      })
    )

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        "/workspaces/2/chat/threads",
        expect.anything()
      )
    )
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull()
  })

  it("opens Studio from a header button and lists the artifacts", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", studioServer())
    const user = userEvent.setup()
    page()
    await screen.findByRole("textbox", { name: "Message" })

    await user.click(screen.getByRole("button", { name: "Studio" }))

    const studio = screen.getByRole("dialog", { name: "Studio" })
    expect(
      await within(studio).findByRole("button", { name: "Report" })
    ).toBeTruthy()
  })

  it("opens an artifact over Studio and returns to the list on back", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", studioServer())
    const user = userEvent.setup()
    page()
    await screen.findByRole("textbox", { name: "Message" })
    await user.click(screen.getByRole("button", { name: "Studio" }))
    const studio = screen.getByRole("dialog", { name: "Studio" })

    await user.click(
      await within(studio).findByRole("button", { name: "Report" })
    )

    const detail = screen.getByRole("dialog", { name: "Details" })
    expect(detail.hasAttribute("inert")).toBe(false)
    await user.click(
      within(detail).getByRole("button", { name: "Back to the chat" })
    )

    expect(screen.queryByRole("dialog", { name: "Details" })).toBeNull()
    expect(
      within(screen.getByRole("dialog", { name: "Studio" })).getByRole(
        "button",
        {
          name: "Report",
        }
      )
    ).toBeTruthy()
  })

  it("has no to-do panel on a phone", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", todoServer())
    page()
    await screen.findByRole("textbox", { name: "Message" })

    expect(screen.queryByRole("heading", { name: "To-do" })).toBeNull()
  })

  it("shows the to-do list in the right column on a desktop, without opening the dialog", async () => {
    stubMedia(false)
    vi.stubGlobal("fetch", todoServer())
    page()
    await screen.findByRole("textbox", { name: "Message" })

    expect(screen.getByRole("heading", { name: "To-do" })).toBeTruthy()
    expect(screen.getByRole("heading", { name: "Studio" })).toBeTruthy()
    expect(
      await screen.findByRole("checkbox", { name: "Read ch. 4" })
    ).toBeTruthy()
    expect(screen.queryByRole("dialog")).toBeNull()
  })

  it("has no Studio header button on a desktop width", async () => {
    stubMedia(false)
    vi.stubGlobal("fetch", studioServer())
    page()
    await screen.findByRole("textbox", { name: "Message" })

    expect(screen.queryByRole("button", { name: "Studio" })).toBeNull()
  })

  it("closes the menu after New chat", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", phoneServer())
    const user = userEvent.setup()
    page()
    await screen.findByRole("textbox", { name: "Message" })
    await user.click(screen.getByRole("button", { name: "Open menu" }))

    await user.click(
      within(screen.getByRole("dialog", { name: "Menu" })).getByRole("button", {
        name: "New chat",
      })
    )

    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull()
  })

  it("opens the to-do list from the chat's header", async () => {
    stubMedia(true)
    vi.stubGlobal("fetch", phoneServer())
    page()
    await screen.findByRole("textbox", { name: "Message" })

    const todo = screen.getByRole("button", { name: "To-do" })
    // The chat's own button, not the sidebar's row, which sits in the closed menu.
    expect(todo.closest("aside")).toBeNull()

    await userEvent.setup().click(todo)

    expect(await screen.findByRole("dialog", { name: "To-do" })).toBeTruthy()
  })

  it("keeps the workspace and the chat when the window crosses the breakpoint", async () => {
    const media = stubMedia(true)
    vi.stubGlobal("fetch", phoneServer())
    page()
    await screen.findByRole("textbox", { name: "Message" })

    act(() => media.set(false))

    expect(screen.queryByRole("button", { name: "Open menu" })).toBeNull()
    const rail = screen.getByRole("navigation", { name: "Workspaces" })
    expect(
      within(rail)
        .getByRole("button", { name: "My Workspace" })
        .getAttribute("aria-current")
    ).toBe("page")
    expect(screen.getByRole("textbox", { name: "Message" })).toBeTruthy()
  })
})

describe("the dashboard on a desktop", () => {
  it("shows the rail and the resize edges, and no menu button", async () => {
    stubMedia(false)
    vi.stubGlobal("fetch", phoneServer())

    page()

    await screen.findByRole("textbox", { name: "Message" })
    expect(screen.getByRole("navigation", { name: "Workspaces" })).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Open menu" })).toBeNull()
    expect(screen.getByLabelText("Resize sidebar")).toBeTruthy()
  })
})
