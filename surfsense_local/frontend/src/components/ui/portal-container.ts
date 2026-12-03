import { createContext, useContext } from "react"

// Menus, dialogs, popovers and tooltips render in a portal on the page's body.
// An element in full screen draws only itself and what is inside it, so a popup
// opened from a full-screen panel would open where nobody can see it. The panel
// supplies itself here while it is full screen, and the popups render inside it.
const PortalContainerContext = createContext<HTMLElement | null>(null)

export const PortalContainerProvider = PortalContainerContext.Provider

/** Where a popup should render: the full-screen element, or undefined for the page. */
export function usePortalContainer(): HTMLElement | undefined {
  return useContext(PortalContainerContext) ?? undefined
}
