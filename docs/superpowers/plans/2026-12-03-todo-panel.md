# To-do panel in the right column Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On a desktop width, the to-do list is a panel above Studio in the right column, with a collapse chevron.

**Architecture:** A new `TodoPanel` reuses `AddTodoForm`, `BoardView` and `useBoard`. `RightPanel` gains an optional `todos` slot stacked above the Studio section. `DashboardPage` fills the slot on desktop only. The sidebar row, the dialog and the phone layout are unchanged.

**Tech Stack:** React, TanStack Query, Vitest and Testing Library, FormatJS messages.

**Spec:** `docs/superpowers/specs/2026-12-03-todo-panel-design.md`

## Global Constraints

- Frontend tools run as `node_modules/.bin/...` from `surfsense_local/frontend` (`pnpm` is not installed).
- Messages: `todos_panel_collapse_aria` "Collapse to-do", `todos_panel_expand_aria` "Expand to-do", in all ten catalogs (`.agents/skills/translate`); the heading reuses `todos_dialog_title`. Regenerate `en.json` with `formatjs extract`, then `formatjs verify` and `node scripts/check_translations.mjs`.
- No backend change. Phone layout and the sidebar's To-do row are unchanged.
- Collapse is saved in `localStorage` beside the right panel's pref in `features/dashboard/chrome-prefs.ts`.
- Commit messages are Conventional Commits, no co-author trailer. Do not push.
- Code, comments and docs stay professional.

## Review Focus

- The corner toggle ("Hide right panel", Docker's browser) must sit on the top heading line: the to-do heading when the panel is shown.
- Collapsed, Studio takes the whole column and still scrolls its own list.
- An inspected citation or artifact still replaces the whole column, including the to-do panel.
- The to-do panel is absent at phone width, and the phone's Studio sheet (which renders `RightPanel` too) shows no to-do panel.
- Adding or ticking a task in the panel refreshes the sidebar dialog's list and the Today page, since they share the `["todos"]` query key.

---

### Task 1: The panel and its collapse

**Files:**
- Create: `surfsense_local/frontend/src/features/todos/todo-panel.tsx`
- Create: `surfsense_local/frontend/src/features/todos/test-board.ts` (helpers moved out of the dialog test)
- Modify: `surfsense_local/frontend/src/features/todos/todo-dialog.test.tsx` (import the helpers)
- Modify: `surfsense_local/frontend/src/features/dashboard/chrome-prefs.ts`
- Test: `surfsense_local/frontend/src/features/todos/todo-panel.test.tsx`

**Interfaces:**
- Produces: `TodoPanel({ toggle }: { toggle?: ReactNode })`; `readTodoPanelOpen(): boolean` (default true) and `writeTodoPanelOpen(open: boolean)` in `chrome-prefs.ts`; from `test-board.ts`: `task(overrides?: Partial<Todo>): Todo`, `boardOf(tasks: Todo[]): Board`, `stubTodos(initial: Todo[])`.
- Consumes: `AddTodoForm`, `BoardView`, `useBoard` (existing), `ColumnHeader` from `@/components/ui/column-header`, `ChevronDownIcon` from `@/components/ui/icons`.

- [ ] **Step 1: Extract the shared test helpers.** Move `task`, `WEEK`, `boardOf` and `stubTodos` out of `todo-dialog.test.tsx` into `test-board.ts` and import them there. Run `node_modules/.bin/vitest run src/features/todos/todo-dialog.test.tsx`. Expected: PASS, unchanged.

- [ ] **Step 2: Write the failing tests** in `todo-panel.test.tsx`, using `stubTodos` and `render` from `@/test-utils`, with `localStorage.clear()` in `beforeEach`:
  - `"shows the add box and the open tasks under a To-do heading"`: heading "To-do", a task titled "Read ch. 4" and the add-task box are on screen without a dialog.
  - `"ticks a task into Done in place"`: clicking the checkbox named "Read ch. 4" sends a PATCH with `done: true`.
  - `"collapses to its heading and remembers it"`: clicking "Collapse to-do" hides the task and the add box and leaves the heading; `readTodoPanelOpen()` is false; a fresh render starts collapsed and offers "Expand to-do".
  - `"puts the toggle on its heading line"`: with `toggle={<button type="button">Hide right panel</button>}` the button is in the heading's parent element.

- [ ] **Step 3: Run to verify they fail.**

Run: `node_modules/.bin/vitest run src/features/todos/todo-panel.test.tsx`
Expected: FAIL, `todo-panel` not found.

- [ ] **Step 4: Implement** `readTodoPanelOpen`/`writeTodoPanelOpen` in `chrome-prefs.ts` (a new key, `"surfsense:todo-panel:v1"`, `"collapsed"` or `"open"`, same try/catch shape as the right panel's). Implement `TodoPanel` in `todo-panel.tsx`: a `section` labelled "To-do" with a `ColumnHeader` row (the `h2` using `todos_dialog_title`, then `toggle`, then a ghost icon button, aria-label the collapse or expand message, `aria-expanded`), and, while open, `AddTodoForm` plus `BoardView` (or `Skeleton` while `useBoard().data` is undefined) in a `min-h-0 flex-1 overflow-y-auto px-3` body. Root classes: `flex min-h-0 flex-col`, plus `flex-1` open and `shrink-0` collapsed. State starts from `readTodoPanelOpen()` and writes on change.

- [ ] **Step 5: Run to verify they pass**, same command. Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add surfsense_local/frontend/src/features/todos surfsense_local/frontend/src/features/dashboard/chrome-prefs.ts
git commit -m "feat(todos): a to-do panel that collapses"
```

### Task 2: Place it above Studio on desktop

**Files:**
- Modify: `surfsense_local/frontend/src/features/dashboard/right-panel.tsx`
- Modify: `surfsense_local/frontend/src/features/dashboard/dashboard-page.tsx`
- Modify: `surfsense_local/frontend/translations/*.json` (ten files; `en.json` generated)
- Test: `surfsense_local/frontend/src/features/dashboard/right-panel.test.tsx`
- Test: `surfsense_local/frontend/src/features/dashboard/dashboard-page.test.tsx` (desktop) and `dashboard-compact.test.tsx` (phone)

**Interfaces:**
- Produces: `RightPanel` prop `todos?: ReactNode`, rendered above the Studio section inside the `aside`; the Studio section becomes its own `min-h-0 flex-1` column holding the existing header and list.
- Consumes: `TodoPanel` from Task 1.

- [ ] **Step 1: Write the failing tests.**
  - `right-panel.test.tsx`: `"stacks the to-do panel above Studio"`: with `todos={<p>to-do</p>}` the text precedes the "Studio" heading (`compareDocumentPosition` FOLLOWING); `"shows no to-do panel over a citation or a Studio result"`: with `inspect` set, "to-do" is absent; existing tests keep passing.
  - `dashboard-page.test.tsx` (copy the nearest existing desktop render and its fetch stub, adding `/todos/board` from `stubTodos`): `"shows the to-do list in the right column without opening the dialog"`: a "To-do" heading and a task are on screen, beside the "Studio" heading, with no dialog open.
  - `dashboard-compact.test.tsx`: `"has no to-do panel on a phone"`: `screen.queryByRole("heading", { name: "To-do" })` is null with the menu and Studio sheets closed.

- [ ] **Step 2: Run to verify they fail.**

Run: `node_modules/.bin/vitest run src/features/dashboard/right-panel.test.tsx src/features/dashboard/dashboard-page.test.tsx src/features/dashboard/dashboard-compact.test.tsx`
Expected: the three new tests FAIL.

- [ ] **Step 3: Implement.** `RightPanel`: add `todos?: ReactNode`; render it first inside the `aside`, then wrap the Studio header and list in `<div className="flex min-h-0 flex-1 flex-col gap-5">`. `toggle` stays on Studio's heading and is only passed when no to-do panel is. In `dashboard-page.tsx`, the desktop `RightPanel` gets `todos={<TodoPanel toggle={IN_CONTAINER ? <CornerToggleSlot className="-mr-1" /> : null} />}` and no `toggle`; the phone's Studio sheet `RightPanel` and the `inspect` path are untouched.

- [ ] **Step 4: Add the messages and translate.** Run `formatjs extract` for `en.json`, add `todos_panel_collapse_aria` and `todos_panel_expand_aria` to the nine other catalogs in sorted position following the translate skill and glossary (the glossary's word for "to-do" per language), then `formatjs compile-folder`, `formatjs verify` and `node scripts/check_translations.mjs`. Expected: 0 problems.

- [ ] **Step 5: Run to verify they pass**, then the whole desktop suite, `tsc -b`, `eslint src/features` and `prettier --check` on the files you touched.

Run: `node_modules/.bin/vitest run --project desktop --tags-filter "!docker"`
Expected: all PASS, no type, lint or format errors in touched files.

- [ ] **Step 6: Commit**

```bash
git add surfsense_local/frontend
git commit -m "feat(dashboard): show the to-do list above Studio in the right column"
```

### Task 3: Docs

**Files:**
- Modify: `docs/architecture/todos.md`, `docs/architecture/phone-layout.md` if it names the right column, and the user page that describes the to-do list (`grep -rn "To-do" www/content/docs/v2/*.mdx`).

- [ ] **Step 1: Update `todos.md`.** The intro's "The list is a dialog the sidebar's To-do row opens" becomes: on a desktop width the list is a panel above Studio in the right column, and the sidebar's To-do row opens the same list in a dialog, which a phone uses. In "The screen", add the panel (add box, the same sections, a chevron that collapses it, saved per browser, the panel gone while a citation or artifact fills the column and at phone width) and add `todo-panel.tsx` to the **Code** line.
- [ ] **Step 2: Update the user page.** Where the to-do list is described, say it sits above Studio in the right panel and can be collapsed, labels quoted exactly as in `translations/en.json`, no dashes in prose.
- [ ] **Step 3: Run** `python3 scripts/check_docs.py`. Expected: 0 problems.
- [ ] **Step 4: Commit**

```bash
git add docs www
git commit -m "docs(todos): describe the to-do panel"
```
