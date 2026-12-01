import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { render } from "@/test-utils"

import type { TodayAction } from "./api"
import { TodayPage } from "./today-page"
import { useToday } from "./use-today"

type Ask = string | number | { text: string; actions: TodayAction[] }

/** The backend's /today routes: the day as text, and answers from a script; every question's body is kept. */
function stubToday(day: string, replies: Ask[]) {
  const bodies: Array<Record<string, unknown>> = []
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).includes("/today/day")) {
        return Response.json({ text: day })
      }
      bodies.push(JSON.parse(String(init?.body)))
      const next = replies.shift() ?? "…"
      if (typeof next === "number") {
        return Response.json(
          { detail: "no chat model selected" },
          { status: next }
        )
      }
      return Response.json(
        typeof next === "string" ? { text: next, actions: [] } : next
      )
    })
  )
  return bodies
}

function Harness({
  onBack = () => {},
  onActions = () => {},
}: {
  onBack?: () => void
  onActions?: (actions: TodayAction[]) => void
}) {
  return <TodayPage today={useToday(onActions)} onBack={onBack} />
}

const opened: TodayAction = {
  action: "open_document",
  workspace_id: 2,
  workspace_name: "Biology 101",
  document_ids: [7],
  all: false,
  title: "Lab notes",
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe("the Today page", () => {
  it("shows the day's text when it opens", async () => {
    stubToday("Overdue: Lab report", [])

    render(<Harness />)

    expect(await screen.findByText("Overdue: Lab report")).toBeTruthy()
  })

  it("asks the day's question in one press and shows the answer", async () => {
    const bodies = stubToday("Nothing.", ["Lab 1 is due tonight."])
    const user = userEvent.setup()
    render(<Harness />)

    await user.click(
      screen.getByRole("button", { name: "What’s going on today?" })
    )

    expect(await screen.findByText("Lab 1 is due tonight.")).toBeTruthy()
    expect(bodies[0].text).toBe("What’s going on today?")
    // The user's own zone goes with it: the server cannot know which day it is.
    expect(String(bodies[0].now)).toMatch(/[+-]\d\d:\d\d$/)
  })

  it("sends the conversation so far, the words only", async () => {
    const bodies = stubToday("Nothing.", [
      { text: "Opening it.", actions: [opened] },
      "Tomorrow is free.",
    ])
    const user = userEvent.setup()
    render(<Harness />)

    const box = screen.getByRole("textbox", { name: "Ask about today" })
    await user.type(box, "open my lab notes{Enter}")
    await screen.findByText("Opening it.")
    await user.type(box, "and tomorrow?{Enter}")

    expect(await screen.findByText("Tomorrow is free.")).toBeTruthy()
    expect(bodies[1].history).toEqual([
      { role: "user", text: "open my lab notes" },
      { role: "assistant", text: "Opening it." },
    ])
  })

  it("says to pick a chat model when there is none", async () => {
    stubToday("Nothing.", [409])
    const user = userEvent.setup()
    render(<Harness />)

    await user.type(
      screen.getByRole("textbox", { name: "Ask about today" }),
      "today?{Enter}"
    )

    expect(
      await screen.findByText("Choose a chat model in Settings first.")
    ).toBeTruthy()
  })

  it("says what a reply did, and hands its actions on", async () => {
    stubToday("Nothing.", [{ text: "Opening it.", actions: [opened] }])
    const onActions = vi.fn()
    const user = userEvent.setup()
    render(<Harness onActions={onActions} />)

    await user.type(
      screen.getByRole("textbox", { name: "Ask about today" }),
      "open my lab notes{Enter}"
    )

    expect(
      await screen.findByText("Opened Lab notes in Biology 101")
    ).toBeTruthy()
    expect(onActions).toHaveBeenCalledWith([opened])
  })

  it("drops a question that failed, so the next one has no unanswered turn before it", async () => {
    const bodies = stubToday("Nothing.", [500, "Fine."])
    const user = userEvent.setup()
    render(<Harness />)

    const box = screen.getByRole("textbox", { name: "Ask about today" })
    await user.type(box, "first{Enter}")
    await screen.findByText("The answer could not be fetched.")
    await user.type(box, "second{Enter}")

    expect(await screen.findByText("Fine.")).toBeTruthy()
    expect(bodies[1].history).toEqual([])
  })

  it("sizes itself to the visible height on a phone, so the keyboard does not cover the box", async () => {
    stubToday("Nothing.", [])
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      value: vi.fn().mockReturnValue({
        matches: true,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      }),
    })
    Object.defineProperty(window, "visualViewport", {
      configurable: true,
      value: {
        height: 480,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      },
    })

    render(<Harness />)

    expect(document.documentElement.style.getPropertyValue("--app-height")).toBe(
      "480px"
    )
    cleanup()
    Object.defineProperty(window, "visualViewport", {
      configurable: true,
      value: undefined,
    })
  })

  it("goes back to the workspace", async () => {
    stubToday("Nothing.", [])
    const onBack = vi.fn()
    const user = userEvent.setup()
    render(<Harness onBack={onBack} />)

    await user.click(screen.getByRole("button", { name: "Back" }))

    expect(onBack).toHaveBeenCalled()
  })
})
