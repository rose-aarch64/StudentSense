import { afterEach, beforeEach, describe, expect, it } from "vitest"
import { cleanup, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { render } from "@/test-utils"

import { readStudioPanelOpen } from "./chrome-prefs"
import { RightPanel } from "./right-panel"

beforeEach(() => localStorage.clear())

afterEach(cleanup)

function withTodos() {
  return (
    <RightPanel
      inspect={null}
      todos={<p>to-do panel</p>}
      studio={<p>format cards</p>}
      artifacts={<p>artifact list</p>}
    />
  )
}

describe("the right panel", () => {
  it("folds Studio to its heading from an arrow, leaving the to-do panel, and remembers it", async () => {
    const user = userEvent.setup()
    render(withTodos())

    await user.click(screen.getByRole("button", { name: "Collapse Studio" }))

    expect(screen.queryByText("format cards")).toBeNull()
    expect(screen.queryByText("artifact list")).toBeNull()
    expect(screen.getByRole("heading", { name: "Studio" })).toBeTruthy()
    expect(screen.getByText("to-do panel")).toBeTruthy()
    expect(readStudioPanelOpen()).toBe(false)

    cleanup()
    render(withTodos())

    expect(screen.getByRole("button", { name: "Expand Studio" })).toBeTruthy()
    expect(screen.queryByText("format cards")).toBeNull()
  })

  it("brings Studio back from its heading", async () => {
    const user = userEvent.setup()
    render(withTodos())
    await user.click(screen.getByRole("button", { name: "Collapse Studio" }))

    await user.click(screen.getByRole("button", { name: "Expand Studio" }))

    expect(screen.getByText("format cards")).toBeTruthy()
    expect(screen.getByText("artifact list")).toBeTruthy()
  })

  it("offers no fold where there is no to-do panel to share the column", () => {
    render(<RightPanel inspect={null} studio={null} artifacts={null} />)

    expect(screen.queryByRole("button", { name: "Collapse Studio" })).toBeNull()
  })

  it("puts the toggle on Studio's heading line", () => {
    render(
      <RightPanel
        inspect={null}
        studio={null}
        artifacts={null}
        toggle={<button type="button">Hide right panel</button>}
      />
    )

    const heading = screen.getByRole("heading", { name: "Studio" })
    expect(
      heading.parentElement?.contains(
        screen.getByRole("button", { name: "Hide right panel" })
      )
    ).toBe(true)
  })

  it("stacks the to-do panel above Studio", () => {
    render(
      <RightPanel
        inspect={null}
        todos={<p>to-do panel</p>}
        studio={null}
        artifacts={null}
      />
    )

    expect(
      screen
        .getByText("to-do panel")
        .compareDocumentPosition(
          screen.getByRole("heading", { name: "Studio" })
        ) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy()
  })

  it("shows no to-do panel over a citation or a Studio result", () => {
    render(
      <RightPanel
        inspect={<p>A preview</p>}
        todos={<p>to-do panel</p>}
        studio={null}
        artifacts={null}
      />
    )

    expect(screen.queryByText("to-do panel")).toBeNull()
  })

  it("shows no toggle over a citation or a Studio result", () => {
    render(
      <RightPanel
        inspect={<p>A preview</p>}
        studio={null}
        artifacts={null}
        toggle={<button type="button">Hide right panel</button>}
      />
    )

    expect(screen.getByText("A preview")).toBeTruthy()
    expect(
      screen.queryByRole("button", { name: "Hide right panel" })
    ).toBeNull()
  })
})
