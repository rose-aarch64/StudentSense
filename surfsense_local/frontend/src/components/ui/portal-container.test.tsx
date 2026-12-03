import type { ReactNode } from "react"
import { afterEach, describe, expect, it } from "vitest"
import { act, cleanup, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { holdLayout } from "@/lib/layout-hold"
import { render, stubFullscreen } from "@/test-utils"

import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "./alert-dialog"
import { DetailPanel } from "./detail-panel"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "./dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "./dropdown-menu"
import { usePortalContainer } from "./portal-container"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "./popover"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "./tooltip"

function Panel({ children }: { children: ReactNode }) {
  return (
    <DetailPanel
      title="Doc"
      ariaLabel="Document"
      closeLabel="Close"
      onClose={() => {}}
      fullscreenable
    >
      {children}
    </DetailPanel>
  )
}

const CASES: { name: string; open: "click" | "hover"; ui: ReactNode }[] = [
  {
    name: "a dropdown menu",
    open: "click",
    ui: (
      <DropdownMenu>
        <DropdownMenuTrigger>Open</DropdownMenuTrigger>
        <DropdownMenuContent>
          <DropdownMenuItem>popup text</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    ),
  },
  {
    name: "an alert dialog",
    open: "click",
    ui: (
      <AlertDialog>
        <AlertDialogTrigger>Open</AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogTitle>Title</AlertDialogTitle>
          <AlertDialogDescription>popup text</AlertDialogDescription>
        </AlertDialogContent>
      </AlertDialog>
    ),
  },
  {
    name: "a dialog",
    open: "click",
    ui: (
      <Dialog>
        <DialogTrigger>Open</DialogTrigger>
        <DialogContent>
          <DialogTitle>Title</DialogTitle>
          <DialogDescription>popup text</DialogDescription>
        </DialogContent>
      </Dialog>
    ),
  },
  {
    name: "a popover",
    open: "click",
    ui: (
      <Popover>
        <PopoverTrigger>Open</PopoverTrigger>
        <PopoverContent>popup text</PopoverContent>
      </Popover>
    ),
  },
  {
    name: "a tooltip",
    open: "hover",
    ui: (
      <Tooltip>
        <TooltipTrigger>Open</TooltipTrigger>
        <TooltipContent>popup text</TooltipContent>
      </Tooltip>
    ),
  },
]

let fullscreen: ReturnType<typeof stubFullscreen> | null = null

afterEach(() => {
  cleanup()
  holdLayout(false)
  fullscreen?.restore()
  fullscreen = null
})

async function open(kind: "click" | "hover") {
  const user = userEvent.setup()
  const trigger = screen.getByText("Open")
  if (kind === "hover") await user.hover(trigger)
  else await user.click(trigger)
  return screen.findByText("popup text")
}

describe("popups inside a full-screen panel", () => {
  it("have no container outside a panel", () => {
    function Probe() {
      return <p>{usePortalContainer() === undefined ? "the page" : "an element"}</p>
    }

    render(<Probe />)

    expect(screen.getByText("the page")).toBeTruthy()
  })

  it.each(CASES)("$name opens in the page normally", async ({ open: kind, ui }) => {
    fullscreen = stubFullscreen()
    render(<Panel>{ui}</Panel>)
    // Before it opens: a modal makes the rest of the page inaccessible.
    const panel = screen.getByRole("complementary", { name: "Document" })

    const popup = await open(kind)

    expect(panel.contains(popup)).toBe(false)
  })

  it.each(CASES)(
    "$name opens inside the panel once it is full screen, where it can be seen",
    async ({ open: kind, ui }) => {
      fullscreen = stubFullscreen()
      render(<Panel>{ui}</Panel>)
      const panel = screen.getByRole("complementary", { name: "Document" })
      act(() => fullscreen!.setElement(panel))

      const popup = await open(kind)

      expect(panel.contains(popup)).toBe(true)
    }
  )
})
