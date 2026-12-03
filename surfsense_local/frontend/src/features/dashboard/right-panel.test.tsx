import { afterEach, describe, expect, it } from "vitest"
import { cleanup, screen } from "@testing-library/react"

import { render } from "@/test-utils"

import { RightPanel } from "./right-panel"

afterEach(cleanup)

describe("the right panel", () => {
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
