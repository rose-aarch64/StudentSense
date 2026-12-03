import type { ReactElement } from "react"
import { QueryClientProvider } from "@tanstack/react-query"
import {
  render as testingLibraryRender,
  type RenderOptions,
} from "@testing-library/react"
import { vi } from "vitest"

import { TooltipProvider } from "@/components/ui/tooltip"
import { createQueryClient } from "@/lib/query-client"

export function render(
  element: ReactElement,
  options?: Omit<RenderOptions, "wrapper">
) {
  const client = createQueryClient()
  return testingLibraryRender(element, {
    wrapper: ({ children }) => (
      // Mirrors main.tsx, where every component renders inside these.
      <QueryClientProvider client={client}>
        <TooltipProvider>{children}</TooltipProvider>
      </QueryClientProvider>
    ),
    ...options,
  })
}

/** What the message box reads: its text, each chip as its name. */
export function boxText(box: Element | null) {
  return (box?.textContent ?? "").replace(/\u200b/g, "")
}

/**
 * The browser's Fullscreen API, which jsdom lacks: it reports itself available,
 * records requests and exits, and lets a test say which element is full screen.
 * `setElement` changes `document.fullscreenElement` and fires `fullscreenchange`,
 * as the browser does on entering and on leaving, with Esc too. Call `restore`
 * in `afterEach`.
 */
export function stubFullscreen() {
  let element: Element | null = null
  const request = vi.fn(() => Promise.resolve())
  const exit = vi.fn(() => Promise.resolve())
  const saved = {
    enabled: Object.getOwnPropertyDescriptor(document, "fullscreenEnabled"),
    element: Object.getOwnPropertyDescriptor(document, "fullscreenElement"),
    exit: Object.getOwnPropertyDescriptor(document, "exitFullscreen"),
    request: Object.getOwnPropertyDescriptor(
      Element.prototype,
      "requestFullscreen"
    ),
  }
  Object.defineProperty(document, "fullscreenEnabled", {
    value: true,
    configurable: true,
  })
  Object.defineProperty(document, "fullscreenElement", {
    get: () => element,
    configurable: true,
  })
  Object.defineProperty(document, "exitFullscreen", {
    value: exit,
    configurable: true,
  })
  Object.defineProperty(Element.prototype, "requestFullscreen", {
    value: request,
    configurable: true,
    writable: true,
  })

  const put = (target: object, name: string, original?: PropertyDescriptor) => {
    if (original) Object.defineProperty(target, name, original)
    else delete (target as Record<string, unknown>)[name]
  }
  return {
    request,
    exit,
    setElement(next: Element | null) {
      element = next
      document.dispatchEvent(new Event("fullscreenchange"))
    },
    restore() {
      put(document, "fullscreenEnabled", saved.enabled)
      put(document, "fullscreenElement", saved.element)
      put(document, "exitFullscreen", saved.exit)
      put(Element.prototype, "requestFullscreen", saved.request)
    },
  }
}

/** Whether the message box refuses writing, as a disabled textarea would. */
export function boxHeld(box: Element | null) {
  return box?.getAttribute("contenteditable") !== "true"
}
