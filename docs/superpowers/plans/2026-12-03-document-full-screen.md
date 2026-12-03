# Document Full Screen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A full-screen button in the Studio output panel and the source preview panel that puts the whole panel in the browser's real Fullscreen mode, with slides fitted to the screen's width.

**Architecture:** `DetailPanel`, which both panels use, gains an opt-in full-screen toggle whose state follows `fullscreenchange`. Both panels opt in. Both PowerPoint viewers lose their width cap under `:fullscreen`.

**Tech Stack:** React, Tailwind, vitest with Testing Library, the browser Fullscreen API, FormatJS messages, the repo's `translate` skill.

**Spec:** `docs/proposals/document-full-screen.md`

## Global Constraints

- The prop is `fullscreenable?: boolean` on `DetailPanel`, default off. The element that goes full screen is the panel's own `aside`, so the header, Download and each viewer's zoom or fit controls come with it.
- The button shows only when `fullscreenable` is true and `document.fullscreenEnabled` is true. It sits in the header's actions area, after `actions` and before the separator.
- The state is whether `document.fullscreenElement` is the panel, kept by a `fullscreenchange` listener on `document`, so leaving with Esc updates it. A click requests Fullscreen on the panel, or calls `document.exitFullscreen()` when the panel is the full-screen element. A refused request changes nothing and raises no error.
- A cleanup on unmount calls `document.exitFullscreen()` when the panel is the full-screen element.
- Messages are owned by `DetailPanel`, in the `app_` family that `dialog.tsx` and `spinner.tsx` use: `app_detail_panel_fullscreen_aria` is "Full screen" and `app_detail_panel_fullscreen_exit_aria` is "Exit full screen". Icons are `ArrowExpand01Icon` (enter) and a new `ArrowShrink01Icon` (exit) in `components/ui/icons.tsx`, from `@hugeicons/core-free-icons`.
- The PowerPoint column drops its `max-w-4xl` cap with the Tailwind variant `[:fullscreen_&]:max-w-none`. The slide renderer refits in its default `contain` mode through its own `ResizeObserver`, so nothing else changes.
- `CitationPanel` does not opt in.
- Interface text goes through the `translate` skill into all ten catalogs. New behaviour follows the `tdd` skill. Commits are Conventional Commits with no `Co-Authored-By` trailer. Run `python scripts/check_docs.py` after any change under `docs/`.
- `pnpm` is not on this machine: run `surfsense_local/frontend/node_modules/.bin/vitest run --project desktop --tags-filter '!docker' <path>`, `node_modules/.bin/tsc -b` and `node_modules/.bin/eslint <path>` from `surfsense_local/frontend`. Run the whole frontend suite once at the end, then the Docker-tagged one.

## Review Focus

1. Leaving full screen with Esc flips the button back, because it follows the event and not the click. Pinned in Task 1.
2. Closing the panel, or opening another document, while in full screen leaves full screen. Pinned in Task 1.
3. A browser that refuses the request, or has no Fullscreen at all, leaves no error and no button state change. Pinned in Task 1.
4. A panel that did not opt in, the citation panel, never shows the button. Pinned in Task 2.
5. Slides use the widened column in full screen. Pinned in Task 3, by class only: jsdom cannot evaluate `:fullscreen`, so how each viewer looks is a manual check (Task 4's last step).

## File Structure

In `surfsense_local/frontend/src/`:

| File | Change |
|---|---|
| `components/ui/detail-panel.tsx` | modify: the toggle, the ref, the listener, the cleanup |
| `components/ui/icons.tsx` | modify: `ArrowShrink01Icon` |
| `test-utils.tsx` | modify: `stubFullscreen()` |
| `components/ui/detail-panel.test.tsx` | create |
| `features/studio/artifact-panel.tsx`, `features/source-preview/source-preview-panel.tsx` | modify: `fullscreenable` |
| `features/file-viewers/slide-column.ts` | create: the shared column class |
| `features/file-viewers/pptx-viewer.tsx`, `features/studio/viewers/pptx-viewer.tsx` | modify: use it |

Translations in `surfsense_local/frontend/translations/` (ten files) and docs.

---

### Task 1: The toggle in `DetailPanel`

**Files:**
- Modify: `components/ui/detail-panel.tsx`, `components/ui/icons.tsx`, `test-utils.tsx`, the ten catalogs
- Test: `components/ui/detail-panel.test.tsx`

**Interfaces:**
- Produces: `DetailPanel` takes `fullscreenable?: boolean`. In `test-utils.tsx`: `stubFullscreen(): { request: Mock; exit: Mock; setElement(element: Element | null): void; restore(): void }`, which defines `document.fullscreenEnabled` as true, `Element.prototype.requestFullscreen` as `request` (resolving), `document.exitFullscreen` as `exit`, and a `document.fullscreenElement` getter; `setElement` changes it and dispatches `fullscreenchange` on `document`; `restore` puts the originals back.

- [ ] **Step 1: Write the failing tests** in `detail-panel.test.tsx`, each rendering `<DetailPanel title="Doc" ariaLabel="Document" closeLabel="Close" onClose={…} fullscreenable>` unless said:
  - `shows no full screen button unless the panel opts in`.
  - `shows no button when the browser has no Fullscreen` (`document.fullscreenEnabled` false or absent).
  - `a click requests Fullscreen on the panel itself` (`request` called, and `request.mock.contexts[0]` is the `aside` named "Document").
  - `the button reads Exit full screen while the panel is full screen, and a click leaves` (`setElement(panel)`, then `exit` called on click).
  - `leaving with Esc flips the button back` (`setElement(null)` after `setElement(panel)`; Review Focus 1).
  - `unmounting while full screen leaves full screen` (Review Focus 2).
  - `a refused request changes nothing and does not throw` (`request` rejects; the label stays "Full screen"; Review Focus 3).
- [ ] **Step 2: Run and see them fail:** `cd surfsense_local/frontend && node_modules/.bin/vitest run --project desktop --tags-filter '!docker' src/components/ui/detail-panel.test.tsx`.
- [ ] **Step 3: Implement** the props, ref, listener, toggle, cleanup, messages and the icon per the Global Constraints; add `stubFullscreen` to `test-utils.tsx`. Regenerate `en.json` with `formatjs extract` (the command in the `translate` skill), translate the two keys into the nine other catalogs with that skill, then run `formatjs verify`, `node scripts/check_translations.mjs` from the repo root, and `formatjs compile-folder`.
- [ ] **Step 4: Run the new test, `tsc -b`, and eslint on the two components** and see them pass.
- [ ] **Step 5: Commit** `feat(frontend): add a full screen toggle to the detail panel`. Include the plan and the proposal in this commit.

---

### Task 2: The two panels opt in

**Files:**
- Modify: `features/studio/artifact-panel.tsx`, `features/source-preview/source-preview-panel.tsx`
- Test: `features/studio/artifact-panel.test.tsx`, `features/source-preview/source-preview-panel.test.tsx`, and the citation panel's test (`features/chat/`, create it if none exists)

**Interfaces:**
- Consumes: `fullscreenable`, `stubFullscreen` from Task 1.

- [ ] **Step 1: Write the failing tests.**
  - In the artifact panel test: `a ready artifact shows a Full screen button` (with `stubFullscreen()` active and a ready artifact as the file's existing tests build one).
  - In the source preview test: `a source preview shows a Full screen button`.
  - In the citation panel test: `the citation panel shows no Full screen button` (Review Focus 4).
- [ ] **Step 2: Run and see the first two fail.**
- [ ] **Step 3: Pass `fullscreenable` to `DetailPanel` in both panels.**
- [ ] **Step 4: Run the three test files plus `src/features/studio`** and see them pass.
- [ ] **Step 5: Commit** `feat(frontend): let documents go full screen from their panels`.

---

### Task 3: Slides fill the screen

**Files:**
- Create: `features/file-viewers/slide-column.ts`
- Modify: `features/file-viewers/pptx-viewer.tsx`, `features/studio/viewers/pptx-viewer.tsx`
- Test: `features/file-viewers/pptx-viewer.test.tsx`

**Interfaces:**
- Produces: `export const SLIDE_COLUMN = "mx-auto max-w-4xl py-6 [:fullscreen_&]:max-w-none"`, used as the `className` of the column `div` that holds the slides in both viewers.

- [ ] **Step 1: Write the failing test.** `the slide column drops its width cap in full screen`: render the file viewer as the existing tests do and assert the column element's `className` contains `max-w-4xl` and `[:fullscreen_&]:max-w-none`.
- [ ] **Step 2: Run and see it fail.**
- [ ] **Step 3: Create the constant and use it in both viewers** in place of `mx-auto max-w-4xl py-6`.
- [ ] **Step 4: Run `src/features/file-viewers` and `src/features/studio`** and see them pass.
- [ ] **Step 5: Commit** `feat(frontend): fit slides to the screen in full screen`.

---

### Task 4: Documents and a check

**Files:**
- Modify: the architecture docs for the Studio viewers and the source preview (find them with `grep -rln "source preview\|DetailPanel" docs/architecture`), `www/content/docs/v2/studio.mdx`, `www/content/docs/v2/sources.mdx`
- Delete: `docs/proposals/document-full-screen.md` (shipped)

- [ ] **Step 1: Update the architecture docs** to say the panels have a full-screen button, that it goes full screen on the whole panel, and that slides drop their width cap there.
- [ ] **Step 2: Update the two user pages**, quoting the labels exactly as `en.json` has them ("Full screen", "Exit full screen"), with no em dashes, en dashes or spaced hyphens, and no internals.
- [ ] **Step 3: Run `python scripts/check_docs.py`** (expect `0 problems`).
- [ ] **Step 4: Commit** `docs(frontend): describe full screen for documents`, deleting the proposal in it.
- [ ] **Step 5: Hand Rose the manual check** for after a deploy, since jsdom cannot show layout: in a real browser, open one of each format in full screen (PDF, Word, Excel, slides, HTML, mind map) from Studio, and a PDF and slides from a source preview; confirm each fills the screen, its zoom or fit controls work, Esc leaves, and closing the panel while full screen returns the app. Note any that do not refit.

---

## Self-Review

- **Spec coverage:** the shared toggle, its state, cleanup and hiding (Task 1); both panels opting in and the citation panel not (Task 2); slides filling the width (Task 3); documents, the deleted proposal and the manual viewer check (Task 4). Fixing a non-PDF viewer that does not refit is conditional on the manual check, as the spec says, and is not a task until something fails.
- **Types:** `fullscreenable` and `stubFullscreen` are defined in Task 1 and used in Task 2; `SLIDE_COLUMN` is defined and used in Task 3.
- **Not in the plan on purpose:** a deploy, a slideshow mode, and the citation panel.
