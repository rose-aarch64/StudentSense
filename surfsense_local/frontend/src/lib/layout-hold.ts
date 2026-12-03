// A panel in full screen is given the whole screen as its viewport, which can
// cross the page's responsive breakpoint. The dashboard would then swap layouts
// and unmount the panel, ending full screen. While a panel holds the layout, a
// layout that follows the window's width keeps the value it had.
let held = false
const listeners = new Set<() => void>()

export function holdLayout(hold: boolean): void {
  if (held === hold) return
  held = hold
  for (const listener of [...listeners]) listener()
}

export function layoutHeld(): boolean {
  return held
}

export function subscribeLayoutHold(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}
