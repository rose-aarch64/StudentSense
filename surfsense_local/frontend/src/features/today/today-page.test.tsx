import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { render } from "@/test-utils"

import { TodayPage } from "./today-page"

/** The backend's /today/day route: the day as text. */
function stubDay(text: string | number) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      typeof text === "number"
        ? Response.json({ detail: "no model" }, { status: text })
        : Response.json({ text })
    )
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe("Today page", () => {
  it("frames the chat it is given under a heading, with a way back", async () => {
    stubDay("It is Tuesday.")
    const onBack = vi.fn()
    const user = userEvent.setup()

    render(
      <TodayPage onBack={onBack}>
        <p>the workspace chat</p>
      </TodayPage>
    )

    expect(screen.getByRole("heading", { name: "Today" })).toBeTruthy()
    expect(screen.getByText("the workspace chat")).toBeTruthy()
    await user.click(screen.getByRole("button", { name: "Back" }))
    expect(onBack).toHaveBeenCalledTimes(1)
  })

  it("shows the day above the chat", async () => {
    stubDay("Overdue:\n- Missed quiz")

    render(
      <TodayPage onBack={() => {}}>
        <p>chat</p>
      </TodayPage>
    )

    expect(await screen.findByText(/Missed quiz/)).toBeTruthy()
  })

  it("still shows the chat when the day cannot be read", async () => {
    stubDay(500)

    render(
      <TodayPage onBack={() => {}}>
        <p>chat</p>
      </TodayPage>
    )

    expect(screen.getByText("chat")).toBeTruthy()
    expect(screen.queryByText(/Overdue/)).toBeNull()
  })
})
