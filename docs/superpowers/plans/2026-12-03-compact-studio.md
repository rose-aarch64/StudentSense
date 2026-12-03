# Studio on the phone layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On a phone width, a sparkle button in the chat header opens Studio (generate panel and artifact list) as a full-screen sheet.

**Architecture:** `CompactColumns` gains a third `CompactSheet` for Studio, rendered before the detail sheet so an opened artifact stacks on top. `dashboard-page.tsx` builds the Studio panel and artifact list once and places them in the desktop `RightPanel` and in the phone sheet.

**Tech Stack:** React, Vitest and Testing Library, FormatJS messages (`pnpm translations`).

**Spec:** `docs/superpowers/specs/2026-12-03-compact-studio-design.md`

## Global Constraints

- Run frontend tools as `node_modules/.bin/...` from `surfsense_local/frontend` (`pnpm` is not installed).
- Message id: `dashboard_compact_studio_aria`, English "Studio"; translated into all ten catalogs per `.agents/skills/translate`.
- Desktop layout unchanged. Studio sheet state is not saved.
- Commit messages are Conventional Commits. No co-author trailer. Do not push.
- Code, comments and docs stay professional.

## Review Focus

- Opening an artifact from the Studio sheet shows the detail sheet above it, and closing the detail leaves the Studio list open.
- Generating from the sheet keeps it open.
- The desktop right column still shows Studio and the list, and an inspected artifact still replaces them.
- A viewport crossing back to desktop with the sheet open leaves no stuck state.

---

### Task 1: Studio sheet and header button

**Files:**
- Modify: `surfsense_local/frontend/src/features/dashboard/compact-header-buttons.tsx`
- Modify: `surfsense_local/frontend/src/features/dashboard/compact-columns.tsx`
- Modify: `surfsense_local/frontend/src/features/dashboard/dashboard-page.tsx`
- Test: `surfsense_local/frontend/src/features/dashboard/compact-columns.test.tsx`
- Test: `surfsense_local/frontend/src/features/dashboard/dashboard-compact.test.tsx`
- Modify: `surfsense_local/frontend/translations/*.json` (ten files, `en.json` generated)

**Interfaces:**
- Produces: `CompactStudioButton({ onClick }: { onClick: () => void })`; `CompactColumns` props `studio: ReactNode`, `studioOpen: boolean`, `onStudioClose: () => void`.
- Consumes: `CompactSheet`, `RightPanel` (`inspect={null}` renders Studio and the list), `AiSparklesIcon` from `@/components/ui/icons`.

- [ ] **Step 1: Write the failing component tests** in `compact-columns.test.tsx`. Add `studio: <p>studio</p>`, `studioOpen: false`, `onStudioClose: vi.fn()` to the `columns()` defaults. Tests:
  - `"keeps Studio out of the accessibility tree until opened"`: `screen.queryByRole("dialog", { name: "Studio" })` is null.
  - `"opens Studio as a sheet that closes from its back button"`: with `studioOpen: true`, the dialog named "Studio" contains "studio"; clicking its "Back to the chat" button calls `onStudioClose`. If two dialogs share that close label, scope with `within(dialog)`.
  - `"stacks the detail sheet above Studio"`: with both open, the "Details" dialog follows the "Studio" dialog in document order (`compareDocumentPosition` FOLLOWING).

- [ ] **Step 2: Run to verify they fail**

Run: `cd surfsense_local/frontend && node_modules/.bin/vitest run src/features/dashboard/compact-columns.test.tsx`
Expected: FAIL, no dialog named "Studio".

- [ ] **Step 3: Implement** `CompactStudioButton` in `compact-header-buttons.tsx` (same shape as `CompactTodoButton`, `AiSparklesIcon`, aria-label via `dashboard_compact_studio_aria`). In `compact-columns.tsx` add the three props and a `CompactSheet side="end"` labelled `dashboard_compact_studio_aria`, close label `dashboard_compact_back_aria`, placed immediately before the detail sheet.

- [ ] **Step 4: Run to verify they pass**, same command. Expected: PASS.

- [ ] **Step 5: Write the failing dashboard tests** in `dashboard-compact.test.tsx` (extend `phoneServer` for `/artifacts` and `/studio` paths the page requests, returning one ready artifact titled "Report" and an empty formats list as the existing Studio tests do; copy their stubs):
  - `"opens Studio from a header button and lists the artifacts"`: click "Studio" button in the chat header; the "Studio" dialog shows "Report".
  - `"opens an artifact over Studio and returns to the list on back"`: click "Report"; the "Details" dialog is shown; click its "Back to the chat"; the Studio dialog still shows "Report".
  - `"keeps Studio off the desktop header"`: with `stubMedia(false)` there is no button named "Studio" in the chat header.

- [ ] **Step 6: Run to verify they fail**

Run: `node_modules/.bin/vitest run src/features/dashboard/dashboard-compact.test.tsx`
Expected: FAIL, no "Studio" button.

- [ ] **Step 7: Implement in `dashboard-page.tsx`**: add `const [studioOpen, setStudioOpen] = useState(false)` beside `todosOpen`. Hoist the `StudioPanel` and `ArtifactList` elements into `studioPanelNode` and `artifactListNode` consts near `detailNode`, and use them in the desktop `RightPanel`. In the compact branch pass `studio={<RightPanel inspect={null} studio={studioPanelNode} artifacts={artifactListNode} />}`, `studioOpen`, `onStudioClose={() => setStudioOpen(false)}`, and give `renderChat` a `headerEnd` fragment with `CompactStudioButton` (opens the sheet) followed by `CompactTodoButton`.

- [ ] **Step 8: Add the message and translate.** Run `node_modules/.bin/formatjs` via `pnpm translations` equivalent (see `package.json` script `translations:extract`) to regenerate `en.json`, then add `dashboard_compact_studio_aria` to the nine other catalogs following the translate skill and glossary ("Studio" stays English where the glossary says so). Run the translations lint script.
  Expected: lint clean.

- [ ] **Step 9: Run the dashboard tests and the full frontend suite**

Run: `node_modules/.bin/vitest run src/features/dashboard` then the full `node_modules/.bin/vitest run`, then `node_modules/.bin/tsc --noEmit` and `node_modules/.bin/eslint src/features/dashboard`.
Expected: all PASS, no type or lint errors.

- [ ] **Step 10: Commit**

```bash
git add surfsense_local/frontend
git commit -m "feat(dashboard): open Studio from the phone layout"
```

### Task 2: Docs

**Files:**
- Modify: `docs/architecture/phone-layout.md`
- Modify: `www/content/docs/v2/studio.mdx`

- [ ] **Step 1: Update `phone-layout.md`.** In "The detail sheet" bullet replace "Studio has no button on a phone." with a new bullet "**Studio.** A sparkle button in the chat's header, beside the to-do button, opens Studio as a sheet: the generate panel above the artifact list. Opening an artifact puts the detail sheet over it, and its back button returns to the list. Not saved." Remove "Studio, " from the first Known gaps bullet and list `compact-studio` wiring in nothing else. Add `CompactStudioButton` to the header-buttons mention only if the Code line names its exports (it names files, so leave it).
- [ ] **Step 2: Update `studio.mdx`.** After the first paragraph add: "On a phone, tap the sparkle button in the chat's header to open Studio."
- [ ] **Step 3: Run** `python scripts/check_docs.py`. Expected: pass.
- [ ] **Step 4: Commit**

```bash
git add docs/architecture/phone-layout.md www/content/docs/v2/studio.mdx
git commit -m "docs(dashboard): describe Studio on the phone layout"
```
