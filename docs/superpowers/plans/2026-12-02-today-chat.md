# Today chat in the real chat window: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Today's chat is a real chat thread in a hidden workspace, rendered by the workspace chat window, whose agent can search and read sources in every workspace and read the open to-dos.

**Architecture:** A hidden `Today` workspace owns the Today thread, so the whole chat stack (threads, streaming, citations, model picker, agent) runs unchanged. Three tools are offered only to threads of that workspace: search every workspace, read any source, list the open to-dos. A fourth switches the page to a workspace. The Today page mounts the workspace chat in a chat-only layout against the hidden workspace's id.

**Tech Stack:** SQLAlchemy and Alembic, FastAPI, the agent tool endpoint (`modules/agent/tool_endpoint`), React with assistant-ui, vitest, pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-today-chat-and-todo-fields-design.md` (section "Today chat"). To-do fields are a separate, finished plan.

## Global Constraints

- Backend in `surfsense_local/backend`, frontend in `surfsense_local/frontend`. New files are vertical slices with one responsibility each (root `AGENTS.md`).
- The hidden workspace has `hidden = true` and is created on first use, named `Today`. It never appears in the workspace list, the rail, counts, Canvas sync, or Today's own workspace-name list.
- The three new tools and the switch tool are offered only to threads whose `workspace_id` is the hidden workspace. Every other thread's guard is unchanged.
- Cross-workspace search skips the hidden workspace and sources that are not ready.
- Search returns at most 5 passages (`SHOWN = 5`), each labelled with its workspace name.
- A new migration adds the column in place, never in batch mode (see `0041`).
- Every new string goes in all ten locale files (`translate` skill).
- Code, comments and docs stay plain. No chat voice.

## Review Focus

- Today's workspace appearing anywhere a user sees workspaces: the rail, Settings, the Canvas picker, a first-run seed.
- A fresh install with only the hidden workspace: it still seeds a first real workspace.
- A normal workspace thread calling `search_all_sources`: refused, not run.
- A source in a workspace deleted mid-conversation: the tool says it is gone, not a 500.
- A reply that moves the user to a workspace they have since deleted: stays on Today with a line saying so.
- The server's time zone differing from the user's when listing to-dos due today (known gap, see Task 3).

---

### Task 1: The hidden workspace

**Files:**
- Create: `surfsense_local/backend/alembic/versions/0043_workspace_hidden.py`, `modules/today/workspace.py`, `tests/integration/today/test_today_workspace.py`
- Modify: `modules/workspaces/models.py`, `modules/workspaces/router.py:43`, `modules/workspaces/seed.py:10`, `modules/today/router.py:40`, `modules/today/resolve_actions.py:23`, `modules/canvas/sync/workspaces.py:39`

**Interfaces:**
- Produces: `Workspace.hidden: Mapped[bool]` (server default false). `get_today_workspace(session: Session) -> Workspace` in `modules/today/workspace.py`, creating the row when absent. `GET /today/workspace` returning `{ "id": int }`. `is_today_workspace(session: Session, workspace_id: int) -> bool` in the same file.

- [ ] **Step 1: Write failing tests.**
  - `test_today_workspace_is_made_once`: two `GET /today/workspace` calls return the same id.
  - `test_the_hidden_workspace_is_not_listed`: after the call, `GET /workspaces` does not include it.
  - `test_a_fresh_install_still_seeds_a_first_workspace`: with only the hidden workspace present, running the seed creates a visible one.
  - `test_canvas_sync_ignores_the_hidden_workspace`: a sync run with the hidden workspace present creates and updates only course workspaces.
- [ ] **Step 2: Run** `uv run pytest -q tests/integration/today/test_today_workspace.py`. Expected: fail.
- [ ] **Step 3:** Add the column to the model and write migration `0043` (`down_revision = "0042"`): `op.add_column("workspaces", sa.Column("hidden", sa.Boolean(), server_default=sa.false(), nullable=False))`; downgrade drops it.
- [ ] **Step 4:** Filter `where(Workspace.hidden.is_(False))` in the five listed sites. Check each against its purpose first: the seed must count only visible workspaces, and Canvas sync must not match the hidden one. Leave `repo_fence.py` and `migration/service.py` alone, with a ledger line saying why.
- [ ] **Step 5:** Implement `workspace.py` and the route in `modules/today/router.py`.
- [ ] **Step 6: Run** the new tests plus `tests/integration/workspaces tests/integration/canvas tests/integration/today`. Expected: pass.

### Task 2: Cross-workspace search and read tools

**Files:**
- Create: `modules/agent/tool_endpoint/search_all_sources.py`, `read_any_source.py`, `today_only.py`
- Modify: `modules/agent/tool_endpoint/offered_tools.py` (`TOOLS`, `listings`, `call`)
- Test: `tests/integration/agent/test_search_all_sources.py`

**Interfaces:**
- Consumes: Task 1's `is_today_workspace`. `retrieve(session, workspace_id, query, top_k, document_ids)` from `shared/search.py` returns `Hit(chunk_id, document_id, content, start_line, end_line, score, title)`.
- Produces: `SEARCH_ALL_SOURCES` and `READ_ANY_SOURCE`, both `Tool` values. `require_today(session: Session, scope: TurnScope) -> None` in `today_only.py`, raising `ToolCallError` for any thread outside the hidden workspace. `listings(scope)` omits Today-only tools for other threads.

- [ ] **Step 1: Write failing tests** with two workspaces holding one ready source each:
  - `search_all_sources finds a passage in each workspace and names it`: the result text contains both workspace names.
  - `search_all_sources returns at most five passages`.
  - `a normal workspace thread cannot call search_all_sources`: the call returns the refusal, and the tool is absent from `tools/list` for that thread.
  - `read_any_source returns a source's text from another workspace`.
  - `read_any_source says a deleted source is gone`.
- [ ] **Step 2: Run** and confirm failure.
- [ ] **Step 3:** `search_all_sources(session, scope, arguments)`: call `retrieve` once per visible workspace with `top_k=PASSAGES`, merge by `score`, keep one hit per document, show `SHOWN = 5` as `<source id=document_id workspace="name" title="...">`, as `search_other_sources.py` does. `read_any_source`: `document_id` argument; refuse a missing or not-ready document; return its chunks in order up to a character cap (builder picks the cap, state it as a constant). Both begin with `require_today`.
- [ ] **Step 4:** Register both in `TOOLS` and filter `listings` so non-Today threads never see them.
- [ ] **Step 5: Run** `uv run pytest -q tests/integration/agent tests/unit`. Expected: pass.

### Task 3: To-do and navigation tools

**Files:**
- Create: `modules/agent/tool_endpoint/list_open_todos.py`, `go_to_workspace.py`
- Modify: `offered_tools.py`
- Test: `tests/integration/agent/test_today_tools.py`

**Interfaces:**
- Consumes: `load_open_tasks(session)` and `day_picture(tasks, now)` from `modules/today`. `ToolResult(text, actions=...)`.
- Produces: `LIST_OPEN_TODOS` and `GO_TO_WORKSPACE`, Today-only. `go_to_workspace` takes `workspace` (a name, resolved as `modules/today/resolve_actions.py` resolves names), optional `titles` and `all`, and returns `ToolResult` whose action is `{"action": "switch_workspace", "workspace_id": int, "document_ids": list[int], "all": bool}`.

- [ ] **Step 1: Write failing tests:** `list_open_todos returns the day picture, with each task's subject and priority`; `go_to_workspace publishes a switch action for a named workspace`; `go_to_workspace on an unknown name returns a refusal listing the real names`.
- [ ] **Step 2:** Confirm failure.
- [ ] **Step 3:** Implement both. `list_open_todos` uses `datetime.now().astimezone()` as `now`. Ruling to ledger: the server's zone can differ from the user's in Docker, so "due today" may be off near midnight; a client-sent zone is the upgrade (known gap in `docs/architecture/today.md`).
- [ ] **Step 4: Run** the new tests and `tests/integration/agent`. Expected: pass.

### Task 4: The Today page in the chat window

**Files:**
- Modify: `surfsense_local/frontend/src/features/dashboard/dashboard-page.tsx` (add a `chatOnly` prop to the workspace view that hides the sources and Studio columns), `features/today/today-page.tsx`, `features/today/api.ts`, `features/today/use-today.ts`
- Test: `features/today/today-page.test.tsx`

**Interfaces:**
- Consumes: `GET /today/workspace` → `{ id: number }`. The existing `useChatRuntime`, `ThreadPanel`, and the workspace list.
- Produces: `TodayPage` renders the chat-only workspace view against the hidden workspace id. A `switch_workspace` action from the thread's UI-action channel calls the dashboard's `workspaces.select(id)` after saving any ticks, as `applyActions` does today.

- [ ] **Step 1: Write failing tests:** `the Today page shows the workspace chat composer, not the bespoke box`; `a switch_workspace action moves the user to that workspace`; `the hidden workspace is not in the rail`.
- [ ] **Step 2:** Confirm failure.
- [ ] **Step 3:** First spike how much of `WorkspaceDashboard` assumes a sources panel; ledger what you find. Add `chatOnly`, thread the hidden workspace through, and replace `TodayPage`'s body. The day's picture box above the chat stays as it is.
- [ ] **Step 4:** Handle `switch_workspace` where the page already handles UI actions (`use-ui-actions.ts`).
- [ ] **Step 5: Run** `node_modules/.bin/vitest run --project desktop --tags-filter "!docker" src/features/today src/features/dashboard` and `node_modules/.bin/tsc -b`. Expected: pass and clean.

### Task 5: Remove the old path and finish

**Files:**
- Modify/delete: `modules/today/router.py` (`/today/ask`), `reply_schema.py`, `resolve_actions.py` (if no longer used), their tests; `features/today/apply-actions.ts` and tests if unused; `docs/architecture/today.md`, `docs/architecture/data-model.md`; the ten locale files for removed and new strings.

- [ ] **Step 1:** `grep` every caller of `/today/ask`, `parse_reply`, `resolve_actions` and `askToday`. Remove what has none. Keep `GET /today/day`, which the page still shows.
- [ ] **Step 2:** Update both docs, delete any Known gap this closes, and add the time-zone gap from Task 3.
- [ ] **Step 3: Run** `python scripts/check_docs.py`, `node scripts/check_translations.mjs`, the full desktop frontend suite, then `uv run pytest -q -n 6`. Expected: all pass.
