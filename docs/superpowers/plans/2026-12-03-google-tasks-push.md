# Google Tasks Push Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Push every SurfSense to-do, one way, into a Google Tasks list named `SurfSense`, so the Android Tasks widget shows them.

**Architecture:** A new `google_tasks` backend module shaped like `canvas`: a one-row connection table, a link table, a push pass run by a timer and by a Sync now route, and a Desktop-type OAuth sign-in with a loopback redirect. A Settings screen modelled on Canvas's drives it.

**Tech Stack:** FastAPI, SQLAlchemy and Alembic (SQLite), `httpx`, pytest; React with TanStack Query and vitest; Caddy; Electron's external-URL allowlist.

**Spec:** `docs/proposals/google-tasks-push.md`

## Global Constraints

- Scope is exactly `https://www.googleapis.com/auth/tasks`; the authorization request uses PKCE (S256), `access_type=offline` and `prompt=consent`.
- Hosts that need Settings > Network consent, asked together under purpose `google_tasks`: `accounts.google.com`, `oauth2.googleapis.com`, `tasks.googleapis.com`.
- The Google list is named `SurfSense`. Nothing outside it is ever read, edited or deleted.
- `due` is the date of `due_at` in `America/New_York` (reuse `local_time` from `modules/todos/board/layout.py`), sent as `YYYY-MM-DDT00:00:00.000Z`; no `due_at` means no `due`.
- Notes: first line is the subject and, when the priority is not `medium`, the priority; then a blank line and the description. No subject, `medium` priority and no description means no notes.
- Status is `completed` when `done_at` is set, else `needsAction`.
- Redirect is `http://127.0.0.1:<Settings.browser_port()>/google-tasks/callback`. The client is a Desktop client.
- Timer: first pass 1 minute after the API starts, then every 15 minutes. `auto_push` becomes true when a sign-in finishes.
- Failure codes recorded on the connection: `google_token_unreadable`, `google_token_refused`, `google_unreachable`, `egress_disabled`, `google_rate_limited`. A `429` or rate-limit `403` stops the pass; a failed pass is never retried at once.
- No route returns the client secret, refresh token or an access token. Secrets use `shared.secrets.encrypt` and `decrypt`.
- New modules: vertical slice, one responsibility per file. Code, comments, commit messages and docs stay plain and professional, with no personality.
- Commits are Conventional Commits with no `Co-Authored-By` trailer. Run `python scripts/check_docs.py` after any change under `docs/`.
- Interface text goes through the `translate` skill. New behaviour follows the `tdd` skill.

## Review Focus

1. A to-do due at 11:59 PM Eastern (stored as the next day in UTC) must land on the Eastern date, not the next one. Pinned in Task 2.
2. The user deletes the `SurfSense` list in Google. The next pass must recreate it, clear every link and push everything again. Pinned in Task 4.
3. The user deletes one task in Google, so a patch answers `404`. The pass must insert it again and replace the link. Pinned in Task 4.
4. A user with more than one page of task lists must still have `SurfSense` found, not created twice. Pinned in Task 3.
5. The refresh token is revoked or expired mid-pass. The error is recorded, no link is written for a request that did not succeed, and the next pass starts clean. Pinned in Task 4.

## File Structure

Create in `surfsense_local/backend/`:

| File | Responsibility |
|---|---|
| `modules/google_tasks/models.py` | the two tables |
| `modules/google_tasks/mapping.py` | to-do to Google task body, and its hash |
| `modules/google_tasks/client.py` | Google's token and Tasks HTTP calls |
| `modules/google_tasks/consent.py` | the Settings > Network check for Google's hosts |
| `modules/google_tasks/push.py` | one push pass |
| `modules/google_tasks/pending_sign_ins.py` | in-memory `state` to PKCE verifier, ten-minute life |
| `modules/google_tasks/sign_in.py` | build the authorization URL, finish the code exchange |
| `modules/google_tasks/schemas.py`, `router.py` | the `/google-tasks` routes |
| `modules/google_tasks/schedule.py` | the timer |
| `alembic/versions/0044_google_tasks.py` | the migration |

Modify: `modules/canvas/consent.py` (a `purpose` parameter), `api/main.py` (router and timer), `../../docker/surfsense/caddy/routes.caddy`, `../electron/src/main/external-url.ts`, `../frontend/src/features/settings/settings-dialog.tsx`, `../frontend/src/features/egress/api.ts`. Create `../frontend/src/features/google-tasks/` and the docs listed in Task 8.

---

### Task 1: Tables and migration

**Files:**
- Create: `modules/google_tasks/__init__.py`, `modules/google_tasks/models.py`, `alembic/versions/0044_google_tasks.py`
- Test: `tests/integration/test_migration_0044.py` (model it on `test_migration_0042.py`)

**Interfaces:**
- Produces: `GoogleTasksConnection` (table `google_tasks_connection`, `CHECK id = 1`) with `client_id: str`, `client_secret_ciphertext: bytes`, `refresh_token_ciphertext: bytes | None`, `list_id: str | None`, `auto_push: bool` (default false), `pushed_at: datetime | None`, `push_error: str | None`, `created_at`, `updated_at`. `GoogleTaskLink` (table `google_task_links`) with `todo_id: int` primary key with no foreign key and no autoincrement, `google_task_id: str`, `content_hash: str`, `updated_at`.

- [ ] **Step 1: Write `test_0044_creates_both_tables_and_allows_only_connection_id_1`.** Upgrade to head, insert a connection with `id=2`, assert the check constraint rejects it; insert a link for a `todo_id` that has no to-do and assert it is accepted.
- [ ] **Step 2: Run it and see it fail:** `cd surfsense_local/backend && uv run pytest tests/integration/test_migration_0044.py -v` (fails: no such table).
- [ ] **Step 3: Write the models and `0044_google_tasks.py`** (`revision "0044"`, `down_revision "0043"`). Create tables with plain `op.create_table`, not batch mode, as the docstring of 0041 requires. Import the models wherever `import_models()` collects them.
- [ ] **Step 4: Run it and see it pass.**
- [ ] **Step 5: Commit** `feat(google-tasks): add the connection and link tables`.

---

### Task 2: The mapping

**Files:**
- Create: `modules/google_tasks/mapping.py`
- Test: `tests/unit/google_tasks/test_mapping.py`

**Interfaces:**
- Consumes: `Todo`, `TodoPriority` from `modules/todos/models.py`; `local_time` from `modules/todos/board/layout.py`.
- Produces: `def due_date(due_at: datetime | None) -> str | None`; `def notes(subject: str | None, priority: TodoPriority, description: str | None) -> str | None`; `def task_body(todo: Todo) -> dict` returning `{"title", "notes", "due", "status"}` with `None` for an absent notes or due, so a patch clears them; `def content_hash(body: dict) -> str` (SHA-256 hex of the body as sorted-key JSON).

- [ ] **Step 1: Write the failing tests.**
  - `test_due_date_is_the_eastern_date_for_a_late_evening_due_time`: `due_date(datetime(2026, 12, 2, 4, 59))` is `"2026-12-01T00:00:00.000Z"` (11:59 PM Eastern on 1 December).
  - `test_due_date_follows_daylight_saving`: a June instant and a December instant at the same UTC time give the Eastern dates the zone rules say.
  - `test_due_date_is_none_without_a_due_time`.
  - `test_notes_has_subject_then_priority_then_description`; `test_notes_omits_medium_priority`; `test_notes_is_none_when_all_are_empty`.
  - `test_task_body_marks_done_tasks_completed`; `test_content_hash_changes_with_any_mapped_field_and_ignores_key_order`.
- [ ] **Step 2: Run and see them fail:** `uv run pytest tests/unit/google_tasks/test_mapping.py -v`.
- [ ] **Step 3: Implement the four functions** with the signatures above and the Global Constraints' formats.
- [ ] **Step 4: Run and see them pass.**
- [ ] **Step 5: Commit** `feat(google-tasks): map a to-do to a Google task`.

---

### Task 3: The Google client

**Files:**
- Create: `modules/google_tasks/client.py`
- Test: `tests/unit/google_tasks/test_client.py` (uses `httpx.MockTransport`, no network)

**Interfaces:**
- Produces: exceptions `GoogleRefusedError` (token endpoint `invalid_grant`, or a `401`), `GoogleRateLimitedError` (`429`, or `403` whose reason is a rate limit), `GoogleNotFoundError` (`404`), `GoogleUnreachableError` (network failure or any other non-2xx). `def refresh_access_token(client_id: str, client_secret: str, refresh_token: str, *, transport: httpx.BaseTransport | None = None) -> str` posting to `https://oauth2.googleapis.com/token`. `class TasksClient` constructed `TasksClient(access_token: str, *, transport: httpx.BaseTransport | None = None)`, a context manager, with `find_list(title: str) -> str | None` (follows `nextPageToken`), `create_list(title: str) -> str`, `insert(list_id: str, body: dict) -> str`, `patch(list_id: str, task_id: str, body: dict) -> None`, `delete(list_id: str, task_id: str) -> None`. Base URL `https://tasks.googleapis.com/tasks/v1`.

- [ ] **Step 1: Write the failing tests.**
  - `test_find_list_follows_pages_until_it_finds_the_title` (title only on page 2).
  - `test_find_list_returns_none_when_no_page_has_it`.
  - `test_refresh_access_token_maps_invalid_grant_to_refused`.
  - `test_a_429_is_rate_limited`; `test_a_403_with_a_rate_limit_reason_is_rate_limited`; `test_a_404_on_patch_is_not_found`; `test_a_timeout_is_unreachable`.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement** with sync `httpx.Client`, a 30-second timeout and `Authorization: Bearer` set once, as `CanvasClient` does. Check Google's Tasks reference for how a patch clears `due` and un-completes a task (it needs `completed` cleared as well); put what the reference says in a one-line comment.
- [ ] **Step 4: Run and see them pass.**
- [ ] **Step 5: Commit** `feat(google-tasks): add the Google token and Tasks client`.

---

### Task 4: The push pass

**Files:**
- Create: `modules/google_tasks/consent.py`, `modules/google_tasks/push.py`
- Modify: `modules/canvas/consent.py` (give `require_hosts` a keyword `purpose: str = PURPOSE`)
- Test: `tests/integration/google_tasks/test_push.py`, with `conftest.py` there holding a fake Google built on `httpx.MockTransport` that records every request

**Interfaces:**
- Consumes: Task 1 models, Task 2 `task_body` and `content_hash`, Task 3 client.
- Produces: `GOOGLE_HOSTS: tuple[str, ...]`; `def require_google(session: Session) -> None` raising `EgressDeniedError` with `purpose="google_tasks"` naming every host not yet allowed. `@dataclass(frozen=True) class PushResult: pushed: int; deleted: int; error: str | None`. `def push_tasks(factory: sessionmaker[Session], *, transport: httpx.BaseTransport | None = None) -> PushResult`. It returns `PushResult(0, 0, "google_not_connected")` with nothing recorded when there is no signed-in connection, and `PushResult(0, 0, "google_tasks_busy")` with nothing recorded when another pass holds the module's lock (a non-blocking `threading.Lock`).

- [ ] **Step 1: Write the failing tests** (each against the fake Google, with Google's hosts allowed in `egress_destinations`):
  - `test_a_new_todo_is_inserted_and_linked`.
  - `test_an_unchanged_todo_makes_no_request`.
  - `test_an_edited_todo_is_patched_and_its_hash_updated`.
  - `test_a_deleted_todo_deletes_its_google_task_and_drops_the_link`; `test_a_404_on_that_delete_still_drops_the_link`.
  - `test_the_list_is_created_once_and_its_id_stored`.
  - `test_a_deleted_google_list_is_recreated_and_every_task_pushed_again` (Review Focus 2).
  - `test_a_404_on_patch_inserts_the_task_again_and_replaces_the_link` (Review Focus 3).
  - `test_a_refused_token_records_google_token_refused_and_writes_no_link` (Review Focus 5).
  - `test_a_rate_limit_stops_the_pass_and_records_google_rate_limited`.
  - `test_a_refused_host_records_egress_disabled_and_makes_no_request`.
  - `test_a_pass_while_another_runs_returns_google_tasks_busy`.
  - `test_a_successful_pass_records_pushed_at_and_clears_the_error`.
- [ ] **Step 2: Run and see them fail:** `uv run pytest tests/integration/google_tasks/test_push.py -v`.
- [ ] **Step 3: Implement the pass** in the order the proposal's "A pass" lists (connection and consent read in a short session; Google called with no session open; one transaction per to-do write; one request at a time). Record the failure code on the connection through `push_error`, as `canvas/refresh/run.py` records its codes.
- [ ] **Step 4: Run these tests and `uv run pytest tests/integration/canvas -q -n 6`** to prove the `require_hosts` change broke nothing.
- [ ] **Step 5: Commit** `feat(google-tasks): add the push pass`.

---

### Task 5: Sign-in and routes

**Files:**
- Create: `modules/google_tasks/pending_sign_ins.py`, `sign_in.py`, `schemas.py`, `router.py`
- Modify: `api/main.py` (`app.include_router(google_tasks_router)` beside `canvas_router`), `../../docker/surfsense/caddy/routes.caddy`, `../electron/src/main/external-url.ts` and `external-url.test.ts`
- Test: `tests/integration/google_tasks/test_routes.py`, `tests/integration/google_tasks/test_sign_in.py`

**Interfaces:**
- Produces: `SCOPE`, `def redirect_uri() -> str`. `def begin(client_id: str) -> str` returning the authorization URL and remembering `state` to its verifier for ten minutes. `def finish(factory, state: str, code: str, *, transport=None) -> None` that exchanges the code, stores the encrypted refresh token, sets `auto_push` true and clears `push_error`; raises `UnknownStateError` for an unknown or expired state and `GoogleRefusedError` for a refused code. Routes under `/google-tasks`: `GET /connection` returning `ConnectionStatus(connected, client_id, signed_in, auto_push, pushed_at, push_error, redirect_uri)`; `PUT /client` taking `{client_id, client_secret}` and keeping any existing sign-in only if the client id is unchanged; `POST /sign-in` calling `require_google` then returning `{authorization_url}`, `409 google_client_missing` without a saved client; `GET /callback` returning a small HTML page saying signed in or why not; `POST /sync` returning `PushResult` and answering `409 google_tasks_busy` when busy; `PATCH /connection` taking `{auto_push: bool}`; `DELETE /connection` deleting the row and every link, and leaving the Google list alone.

- [ ] **Step 1: Write the failing tests.**
  - `test_begin_builds_a_url_with_scope_pkce_offline_and_the_loopback_redirect` (parse the query; assert `code_challenge_method=S256`, `access_type=offline`, `prompt=consent`, `scope` equal to `SCOPE`).
  - `test_finish_stores_an_encrypted_refresh_token_and_turns_auto_push_on`.
  - `test_finish_rejects_an_unknown_state_and_an_expired_one`.
  - `test_sign_in_is_refused_with_the_consent_prompt_until_google_hosts_are_allowed` (the `403 egress_disabled` with `purpose: "google_tasks"`).
  - `test_the_connection_status_never_contains_a_secret`.
  - `test_put_client_with_a_new_client_id_signs_the_user_out`.
  - `test_sync_runs_a_pass_now_even_with_auto_push_off`.
  - `test_delete_removes_secrets_and_links`.
  - In `external-url.test.ts`: `allows Google's sign-in page that returns to the API's loopback callback` and `refuses Google's sign-in page with any other redirect`.
- [ ] **Step 2: Run and see them fail:** `uv run pytest tests/integration/google_tasks -v`; `cd ../electron && pnpm test`.
- [ ] **Step 3: Implement** the backend as listed. Add `isGoogleSignIn` to `external-url.ts`: host `accounts.google.com`, path `/o/oauth2/v2/auth`, `response_type=code`, S256 PKCE, and a `redirect_uri` matching `^http://127\.0\.0\.1:\d{4,5}/google-tasks/callback$`. Add this to `routes.caddy`, beside the plugin callback:
  ```
  handle /google-tasks/callback {
  	reverse_proxy 127.0.0.1:{$SURFSENSE_API_PORT}
  }
  ```
  No access-service change is needed: `isPublicPath` in `headless/access/verify.ts` already lets every path outside `/api/` through, which is how the other sign-in callbacks pass.
- [ ] **Step 4: Run the backend tests, `cd ../electron && pnpm test`, and `cd ../headless && pnpm test`** (a Caddy routes test may exist there; extend it with the new route if so).
- [ ] **Step 5: Commit** `feat(google-tasks): add the sign-in and routes`.

---

### Task 6: The timer

**Files:**
- Create: `modules/google_tasks/schedule.py`
- Modify: `api/main.py` (add `pushing_periodically(session_factory)` to the `async with` in `lifespan`, with a comment that it is not a licence loop)
- Test: `tests/integration/google_tasks/test_schedule.py` (model it on `tests/integration/canvas/test_refresh_schedule.py`)

**Interfaces:**
- Produces: `FIRST_AFTER = timedelta(minutes=1)`, `EVERY = timedelta(minutes=15)`. `async def push_if_enabled(factory) -> PushResult | None`, which is `None` unless a connection is signed in and `auto_push` is true. `pushing_periodically(factory, *, first_after=FIRST_AFTER, every=EVERY)`, an async context manager with the same stop behaviour as `refreshing_periodically`.

- [ ] **Step 1: Write the failing tests.**
  - `test_a_pass_with_auto_push_off_asks_google_nothing`.
  - `test_the_timer_runs_a_pass_after_the_first_delay_and_again_after_every` (with 50 ms intervals).
  - `test_a_failed_pass_waits_for_the_next_interval`.
  - `test_stopping_waits_briefly_for_a_pass_under_way_then_cancels`.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement** by copying the structure of `canvas/refresh/schedule.py`; `push_if_enabled` calls `push_tasks` in `asyncio.to_thread`.
- [ ] **Step 4: Run these tests, then `uv run pytest -q -n 6`** for the full backend suite, once, with nothing else running.
- [ ] **Step 5: Commit** `feat(google-tasks): push on a timer`.

---

### Task 7: The Settings screen

**Files:**
- Create: `frontend/src/features/google-tasks/{api.ts, use-google-tasks.ts, google-tasks-settings.tsx, client-form.tsx, connected-panel.tsx, error-text.ts, google-tasks-settings.test.tsx}`
- Modify: `frontend/src/features/settings/settings-dialog.tsx` (a Google Tasks section beside Canvas), `frontend/src/features/egress/api.ts` (wording for purpose `google_tasks`, beside `canvas`, with a test beside `describe-canvas.test.ts`), the translation files through the `translate` skill
- Test: `google-tasks-settings.test.tsx`

**Interfaces:**
- Consumes: the Task 5 routes and `ConnectionStatus`.
- Produces: `useGoogleTasks()` returning the query, and mutations `useSaveClient`, `useSignIn`, `useSyncNow`, `useSetAutoPush`, `useDisconnect`, as `features/canvas/use-canvas.ts` shapes its own (each `mutationFn` wrapped). `errorText(code: string): string` for the five failure codes, where `google_token_refused` mentions that an app left in Testing signs out after seven days.

- [ ] **Step 1: Write the failing tests.**
  - `shows the redirect to register and the steps before a client is saved`.
  - `saving a client then Connect opens the authorization URL in the browser` (open it the way `features/plugins/details/connect-plugin-button.tsx` opens a plugin sign-in).
  - `shows the last push time when connected and the error text when the last push failed`.
  - `Sync now calls the route and refreshes the status`.
  - `states that the sync is one way`.
  - `a refused egress opens the network prompt worded for Google Tasks`.
- [ ] **Step 2: Run and see them fail:** `cd surfsense_local/frontend && pnpm test google-tasks`.
- [ ] **Step 3: Implement** with the `frontend-workflow` skill first and the `shadcn` skill for components, matching `features/canvas/`. After a sign-in starts, poll the connection query until `signed_in` or ten minutes pass.
- [ ] **Step 4: Run `pnpm test`, `pnpm typecheck` if the package defines it, and, for any branch gated on `IN_CONTAINER`, `pnpm test:docker`.**
- [ ] **Step 5: Commit** `feat(google-tasks): add the Settings screen`.

---

### Task 8: Docs

**Files:**
- Create: `docs/architecture/google-tasks.md`, a user page under `www/content/docs/v2/` (follow `www/AGENTS.md#user-docs`)
- Modify: `docs/proposals/google-tasks-push.md` (what `scripts/check_docs.py` and the repo say a built proposal becomes), `docs/architecture/data-model.md` (both tables), `docs/architecture/egress.md` (the purpose and the three hosts), `docs/architecture/docker.md` (the callback route and the known gap that a sign-in from another device on a LAN name cannot finish)

- [ ] **Step 1: Write the architecture doc** from what was built: code links, routes table, the pass, the mapping, error codes, Known gaps (one-way; no time of day; sign-in on the host only in Docker; Testing-mode tokens expire in seven days).
- [ ] **Step 2: Write the user page**: create a Desktop OAuth client, enable the Tasks API, add the scope, publish the app, enter the client, Connect, add the Tasks widget and pick the `SurfSense` list.
- [ ] **Step 3: Run `python scripts/check_docs.py`.** Expected: `0 problems`.
- [ ] **Step 4: Commit** `docs(google-tasks): describe the push and how to set it up`.

---

## Self-Review

- **Spec coverage:** goals, mapping, pass, routes, error codes, consent, the screen, docs and every "left to the builder" item map to Tasks 1 to 8. The two items the proposal missed, the Electron allowlist and the Caddy callback route, are in Task 5.
- **Types:** `PushResult(pushed, deleted, error)` is used the same way in Tasks 4, 5 and 6; `require_google` and `GOOGLE_HOSTS` are defined in Task 4 and consumed in Task 5.
- **Open items carried:** whether `auth/tasks` is a sensitive scope is answered on the user's Google consent screen; Task 3's step on how a patch clears `due` and `completed` is the one API detail to confirm against Google's reference, not from memory.
