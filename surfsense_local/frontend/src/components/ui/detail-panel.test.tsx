import { afterEach, describe, expect, it } from "vitest"
import { act, cleanup, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { holdLayout, layoutHeld } from "@/lib/layout-hold"
import { render, stubFullscreen } from "@/test-utils"

import { DetailPanel } from "./detail-panel"

function panel(props: { fullscreenable?: boolean } = {}) {
  return (
    <DetailPanel
      title="Doc"
      ariaLabel="Document"
      closeLabel="Close"
      onClose={() => {}}
      {...props}
    >
      <p>body</p>
    </DetailPanel>
  )
}

let fullscreen: ReturnType<typeof stubFullscreen> | null = null

function withFullscreen() {
  fullscreen = stubFullscreen()
  return fullscreen
}

afterEach(() => {
  cleanup()
  holdLayout(false)
  fullscreen?.restore()
  fullscreen = null
})

describe("DetailPanel full screen", () => {
  it("shows no full screen button unless the panel opts in", () => {
    withFullscreen()

    render(panel())

    expect(screen.queryByRole("button", { name: "Full screen" })).toBeNull()
  })

  it("shows no button when the browser has no Fullscreen", () => {
    render(panel({ fullscreenable: true }))

    expect(screen.queryByRole("button", { name: "Full screen" })).toBeNull()
  })

  it("a click requests Fullscreen on the panel itself", async () => {
    const stub = withFullscreen()
    const user = userEvent.setup()
    render(panel({ fullscreenable: true }))

    await user.click(screen.getByRole("button", { name: "Full screen" }))

    expect(stub.request).toHaveBeenCalledTimes(1)
    expect(stub.request.mock.contexts[0]).toBe(
      screen.getByRole("complementary", { name: "Document" })
    )
  })

  it("reads Exit full screen while the panel is full screen, and a click leaves", async () => {
    const stub = withFullscreen()
    const user = userEvent.setup()
    render(panel({ fullscreenable: true }))

    act(() =>
      stub.setElement(screen.getByRole("complementary", { name: "Document" }))
    )
    await user.click(
      await screen.findByRole("button", { name: "Exit full screen" })
    )

    expect(stub.exit).toHaveBeenCalledTimes(1)
  })

  it("leaving with Esc flips the button back", async () => {
    const stub = withFullscreen()
    render(panel({ fullscreenable: true }))
    act(() =>
      stub.setElement(screen.getByRole("complementary", { name: "Document" }))
    )
    expect(
      await screen.findByRole("button", { name: "Exit full screen" })
    ).toBeTruthy()

    act(() => stub.setElement(null))

    expect(
      await screen.findByRole("button", { name: "Full screen" })
    ).toBeTruthy()
  })

  it("unmounting while full screen leaves full screen", () => {
    const stub = withFullscreen()
    const { unmount } = render(panel({ fullscreenable: true }))
    act(() =>
      stub.setElement(screen.getByRole("complementary", { name: "Document" }))
    )

    unmount()

    expect(stub.exit).toHaveBeenCalledTimes(1)
  })

  it("holds the page layout from the click until full screen ends", async () => {
    const stub = withFullscreen()
    const user = userEvent.setup()
    render(panel({ fullscreenable: true }))
    expect(layoutHeld()).toBe(false)

    await user.click(screen.getByRole("button", { name: "Full screen" }))
    expect(layoutHeld()).toBe(true)

    act(() =>
      stub.setElement(screen.getByRole("complementary", { name: "Document" }))
    )
    expect(layoutHeld()).toBe(true)
    act(() => stub.setElement(null))
    expect(layoutHeld()).toBe(false)
  })

  it("lets the layout go when the browser refuses the request", async () => {
    const stub = withFullscreen()
    stub.request.mockRejectedValue(new Error("denied"))
    const user = userEvent.setup()
    render(panel({ fullscreenable: true }))

    await user.click(screen.getByRole("button", { name: "Full screen" }))

    await waitFor(() => expect(layoutHeld()).toBe(false))
  })

  it("lets the layout go when the panel unmounts in full screen", async () => {
    const stub = withFullscreen()
    const user = userEvent.setup()
    const { unmount } = render(panel({ fullscreenable: true }))
    await user.click(screen.getByRole("button", { name: "Full screen" }))
    act(() =>
      stub.setElement(screen.getByRole("complementary", { name: "Document" }))
    )
    expect(layoutHeld()).toBe(true)

    unmount()

    expect(layoutHeld()).toBe(false)
  })

  it("does not release a hold another panel took", () => {
    const stub = withFullscreen()
    const { unmount } = render(panel({ fullscreenable: true }))
    act(() => holdLayout(true))
    act(() => stub.setElement(document.body))

    unmount()

    expect(layoutHeld()).toBe(true)
  })

  it("unmounting while another element is full screen leaves it alone", () => {
    const stub = withFullscreen()
    const { unmount } = render(panel({ fullscreenable: true }))
    act(() => stub.setElement(document.body))

    unmount()

    expect(stub.exit).not.toHaveBeenCalled()
  })

  it("a refused request changes nothing and does not throw", async () => {
    const stub = withFullscreen()
    stub.request.mockRejectedValue(new Error("denied"))
    const user = userEvent.setup()
    render(panel({ fullscreenable: true }))

    await user.click(screen.getByRole("button", { name: "Full screen" }))

    await waitFor(() => expect(stub.request).toHaveBeenCalledTimes(1))
    expect(screen.getByRole("button", { name: "Full screen" })).toBeTruthy()
  })
})
