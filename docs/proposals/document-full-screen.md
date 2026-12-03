---
status: proposed
code:
  - surfsense_local/frontend/src/components/ui/detail-panel.tsx
  - surfsense_local/frontend/src/features/studio/
  - surfsense_local/frontend/src/features/source-preview/
  - surfsense_local/frontend/src/features/file-viewers/
---

# Full screen for documents

Draft for approval, 2026-12-03.

## Intent

A document shown in the app sits in a side panel, beside the chat or the source list. The user wants to see the whole document without it being in the corner, and to show a presentation large.

## Goals

- A full-screen button in the header of the Studio output panel and of the source preview panel, so every document those panels show (PDF, Word, Excel, slides, HTML, mind map) can go full screen.
- The browser's real Fullscreen mode, so everything else is hidden. Esc or the same button leaves it.
- The panel's header stays in full screen, so the title, Download and each viewer's zoom or fit control still work.
- Slides fill the screen's width in full screen.
- Closing the panel, or opening another document, while in full screen leaves full screen.

## Non-goals

- A one-slide-at-a-time slideshow with arrow keys. A separate step, if wanted.
- The chat's citation panel, which shows text excerpts, not documents.
- A keyboard shortcut, or remembering that the user was in full screen.

## Anti-goals

- Leaving the user in full screen with no way out, or with the app's own window controls hidden after the panel is gone.
- A button that does nothing where the browser cannot do it.

## Constraints

- **Electron** approves a permission it has no handler for, and its permission handlers leave fullscreen alone (`permissions/handlers.ts`). The window is fullscreen-capable (the menu has `togglefullscreen`). Not tried with an element, only read.
- **Docker:** the Caddy config sets no `Permissions-Policy`, so nothing blocks it there.
- **Browsers without element Fullscreen** (I recall iPhone Safari is one) report `document.fullscreenEnabled` false; the button is then not shown.
- The PDF viewers already refit to their stage with a `ResizeObserver` at page width. The PowerPoint viewers show a scrolling column capped at `max-w-4xl` (about 900 px), so a bigger stage alone leaves slides small. The slide renderer has a fit-to-container-width mode.
- Word, Excel, HTML and mind map viewers are not known to refit on a bigger stage.

## Approaches

1. **Real Fullscreen on the whole panel, from one shared button in `DetailPanel` (chosen).** One place, every viewer, and the header controls stay.
2. **The panel fills the app window.** Rejected: it keeps the app's frame around it, which is wrong for presentations, and needs its own Esc handling.

## Design

- `DetailPanel` takes an optional `fullscreenable` prop, off by default. When on, and when `document.fullscreenEnabled`, the header shows a toggle button next to the viewer's own actions.
- The element that goes full screen is the panel itself, so its header comes with it. It already has the app background, so it fills the screen.
- The button's state follows the `fullscreenchange` event and compares `document.fullscreenElement` with the panel, so leaving with Esc updates it. It reads "Full screen" or "Exit full screen", with the matching icon. A request the browser refuses changes nothing.
- A cleanup on unmount calls `document.exitFullscreen()` if this panel is the full-screen element, which covers closing the panel and opening another document.
- `ArtifactPanel` and `SourcePreviewPanel` set `fullscreenable`; `CitationPanel` does not.
- Both PowerPoint viewers lose the width cap in full screen, with a `:fullscreen` selector on their column, and fit slides to the container's width.
- The other viewers are opened in full screen in a real browser by the builder, and any that does not refit is fixed there: a Word zoom, a mind-map `fit()`, an Excel table.
- Two new messages in ten catalogs through the `translate` skill, and one more icon.
- Documents: the Studio and source-preview architecture docs, and the user pages for Studio and sources, mention the button.

## Left to the builder

- Tests for `DetailPanel`: no button unless `fullscreenable`; none when Fullscreen is unavailable; a click requests it on the panel; the label and icon follow `fullscreenchange`; leaving with Esc flips them back; unmount while full screen exits; the two panels show the button and the citation panel does not.
- A test that the PowerPoint column has no width cap under `:fullscreen`, as a class assertion.
- The icon for "exit", which the icon set may not have yet.
- Which architecture docs hold the viewers and the source preview.

## Open

- Not tried in the Electron window or the Docker browser; the real check is the user pressing the button.
- How each non-PDF, non-PowerPoint viewer behaves on a bigger stage is unknown until it is opened.
