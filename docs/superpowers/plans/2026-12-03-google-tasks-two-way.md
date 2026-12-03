# Google Tasks Two-Way Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tasks added in Google become to-dos, and a tick or untick made in Google marks the linked to-do done or not done, with SurfSense winning a clash.

**Architecture:** Each pass lists the whole SurfSense list in Google, then decides everything in one database transaction (match, done state, create), then runs the existing push. A new `google_done` column on each link remembers what Google last showed.

**Tech Stack:** FastAPI, SQLAlchemy and Alembic (SQLite), `httpx`, pytest; React and vitest for one screen test; the repo's `translate` skill for ten catalogs.

**Spec:** `docs/proposals/google-tasks-two-way.md`

## Global Constraints

- The list request sets `showCompleted=true` and `showHidden=true`, `maxResults=100`, and follows `nextPageToken`. A task deleted in Google is not returned and is ignored.
- A to-do made from a Google task has `source` manual, no workspace, no subject, medium priority, title cut to 500 characters, description (the task's notes) cut to 5000 and none when empty, and `due_at` of 23:59 `America/New_York` on the task's date, stored the way every `due_at` is (a naive UTC moment), so `due_date()` returns the same date.
- A task with a blank title is not made into a to-do. A subtask arrives as an ordinary to-do.
- `done_at` for a tick read back is Google's `completed` time, or now when there is none, as an aware UTC moment, the way the to-do route stamps it (`datetime.now(UTC)`). An untick clears it.
- A Google task is linked if any link row names its id, including a link whose to-do is gone.
- The decisions for all links are made inside one transaction from the rows as they are then. Google is read before it, with no session open.
- A matched pair's `content_hash` is the hash of Google's body, so a difference is settled by the push. A created or adopted to-do's `content_hash` is the hash of its own body, so the push does not send it back.
- SurfSense wins when both sides changed and differ. No new switch, no new timer, no count in the screen, no change to the routes.
- Code, comments, commit messages and docs stay plain and professional, with no personality. Commits are Conventional Commits with no `Co-Authored-By` trailer. Run `python scripts/check_docs.py` after any change under `docs/`. Interface text goes through the `translate` skill. New behaviour follows the `tdd` skill.
- Run the full backend suite once as `uv run pytest -q -n 6` and the frontend after it, not beside it.

## Review Focus

1. A phone tick arrives while the same to-do was edited in SurfSense: SurfSense wins, nothing is lost, nothing is echoed back. Pinned in Task 4.
2. Disconnecting and connecting again makes no duplicates in Google or in SurfSense. Pinned in Task 5.
3. A to-do the user deleted in SurfSense, whose link still exists, is not made again from Google. Pinned in Task 4.
4. A due date maps to a to-do and back to the same date across a daylight-saving change. Pinned in Task 2.
5. A Google task with a blank, very long or odd title, or very long notes, never crashes the pass. Pinned in Tasks 2 and 4.

## File Structure

In `surfsense_local/backend/`:

| File | Change |
|---|---|
| `alembic/versions/0045_google_done.py` | create: the column and its backfill |
| `modules/google_tasks/models.py` | modify: `GoogleTaskLink.google_done` |
| `modules/google_tasks/mapping.py` | modify: three functions for the Google-to-to-do direction |
| `modules/google_tasks/client.py` | modify: `list_tasks` |
| `modules/google_tasks/pull.py` | create: the decision step |
| `modules/google_tasks/push.py` | modify: call the read and decision steps, write `google_done` on a push |
| `tests/integration/google_tasks/conftest.py` | modify: the fake Google lists tasks and can make and tick them |

Frontend: one test and the English message. Translations in ten catalogs, `PRIVACY.md`, the user page, the architecture doc and a new ADR.

---

### Task 1: The `google_done` column

**Files:**
- Create: `alembic/versions/0045_google_done.py`
- Modify: `modules/google_tasks/models.py`
- Test: `tests/integration/test_migration_0045.py` (model it on `test_migration_0044.py`)

**Interfaces:**
- Produces: `GoogleTaskLink.google_done: Mapped[bool | None]`, column `google_done` (boolean, nullable). Revision `0045`, `down_revision "0044"`, added in place with `ALTER TABLE ... ADD COLUMN`, as 0041 does.

- [ ] **Step 1: Write the failing tests.**
  - `test_a_link_is_backfilled_from_its_to_dos_done_state`: upgrade to `0044`, insert a done to-do, an open to-do, a link for each, upgrade to `0045`; assert `google_done` is 1 for the first and 0 for the second.
  - `test_a_link_whose_to_do_is_gone_is_left_null`.
  - `test_downgrade_keeps_the_links` (the column drops, the rows stay).
- [ ] **Step 2: Run and see them fail:** `cd surfsense_local/backend && uv run pytest tests/integration/test_migration_0045.py -v` (no revision `0045`).
- [ ] **Step 3: Implement** the model column and the revision, with the backfill as one `UPDATE google_task_links SET google_done = (SELECT todos.done_at IS NOT NULL FROM todos WHERE todos.id = google_task_links.todo_id)`.
- [ ] **Step 4: Run the new test and `uv run pytest tests/integration/test_migrations.py -q`** (the drift test between models and migrations) and see both pass.
- [ ] **Step 5: Commit** `feat(google-tasks): remember what Google last showed for each link`. Include the plan file in this commit.

---

### Task 2: The Google-to-to-do mapping

**Files:**
- Modify: `modules/google_tasks/mapping.py`
- Test: `tests/unit/google_tasks/test_mapping.py`

**Interfaces:**
- Consumes: `local_time`, `BOARD_ZONE` from `modules/todos/board/layout.py`; `due_date`, `notes`, `task_body`, `content_hash` already in `mapping.py`.
- Produces:
  - `def due_at_from(due: str | None) -> datetime | None`: a Google `due` string to the to-do's `due_at`, 23:59 `America/New_York` on that date as a naive UTC moment; `None` for `None`.
  - `def google_body(task: dict) -> dict`: a Google task as `{"title", "notes", "due", "status"}`, the shape `task_body` returns, with `None` for an absent notes or due and a blank title kept as is, so `content_hash(google_body(task))` is the hash of what Google holds.
  - `def todo_fields(task: dict, now: datetime) -> dict | None`: `{"title", "description", "due_at", "done_at"}` for a new to-do, or `None` when the title is blank after stripping. Title cut to 500 and description to 5000, `description` `None` when empty, `done_at` an aware UTC datetime from `task["completed"]` (RFC 3339), else `now`, only when `task["status"] == "completed"`, else `None`.

- [ ] **Step 1: Write the failing tests.**
  - `test_due_at_from_round_trips_to_the_same_date`: for `2026-12-01`, `2026-06-15`, `2026-03-08` and `2026-11-01` (the daylight-saving days), `due_date(due_at_from(f"{d}T00:00:00.000Z")) == f"{d}T00:00:00.000Z"`.
  - `test_due_at_from_is_none_without_a_due`.
  - `test_google_body_has_the_shape_of_task_body_and_hashes_the_same_for_equal_tasks`: a to-do's `task_body` and the `google_body` of the task Google would hold for it have equal `content_hash`.
  - `test_todo_fields_cuts_a_long_title_and_long_notes` (501 and 5001 characters become 500 and 5000).
  - `test_todo_fields_is_none_for_a_blank_title` (empty and spaces).
  - `test_todo_fields_takes_done_at_from_completed_or_now` (a `completed` time, and none).
  - `test_todo_fields_leaves_an_open_task_not_done`.
- [ ] **Step 2: Run and see them fail:** `uv run pytest tests/unit/google_tasks/test_mapping.py -v`.
- [ ] **Step 3: Implement** the three functions with the signatures above.
- [ ] **Step 4: Run and see them pass.**
- [ ] **Step 5: Commit** `feat(google-tasks): map a Google task to a to-do`.

---

### Task 3: Listing the tasks

**Files:**
- Modify: `modules/google_tasks/client.py`
- Test: `tests/unit/google_tasks/test_client.py`

**Interfaces:**
- Produces: `TasksClient.list_tasks(self, list_id: str) -> list[dict]`: every task of the list, as Google returns them, following `nextPageToken`, with query `showCompleted=true`, `showHidden=true` and `maxResults=100`. A `404` raises `GoogleNotFoundError` as every other call does.

- [ ] **Step 1: Write the failing tests.**
  - `test_list_tasks_asks_for_completed_and_hidden_tasks_100_at_a_time` (assert the query).
  - `test_list_tasks_follows_pages_and_returns_every_task` (two pages).
  - `test_list_tasks_returns_an_empty_list_for_a_list_with_no_items` (no `items` key).
  - `test_list_tasks_404_is_not_found`.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement** on the pattern of `find_list`.
- [ ] **Step 4: Run and see them pass.**
- [ ] **Step 5: Commit** `feat(google-tasks): list the tasks of a list`.

---

### Task 4: The decision step

**Files:**
- Create: `modules/google_tasks/pull.py`
- Test: `tests/integration/google_tasks/test_pull.py`

**Interfaces:**
- Consumes: Task 1's `google_done`, Task 2's functions, `task_body` and `content_hash`, `Todo`, `TodoSource`, `GoogleTaskLink`.
- Produces: `@dataclass(frozen=True) class PullResult: created: int; adopted: int; matched: int`, and `def apply_google(factory: sessionmaker[Session], tasks: list[dict], *, now: datetime | None = None) -> PullResult`. One transaction. In this order:
  1. **Match.** Pair each Google task no link names with a to-do that has no link row, of the same title and the same due date (`mapping.due_date(todo.due_at)` equals the task's `due`, both none counting as equal), one to one, lowest to-do id first, in Google's order. Each pair gets a link: `google_done` is Google's state, `content_hash` is `content_hash(google_body(task))`.
  2. **Done state**, for every link whose Google task is in `tasks`: with `G`, `L` and `D` as in the spec, `G == L` does nothing; `G != L` and `D == L` adopts Google (`done_at` per the Global Constraints, `google_done = G`, `content_hash` of the changed to-do's `task_body`); `G != L` and `D == G` sets `google_done = G`; otherwise nothing is written.
  3. **Create.** Each Google task still unlinked becomes a to-do from `todo_fields` and a link (`google_done` is Google's state, `content_hash` of the new to-do's `task_body`), unless `todo_fields` is `None`.

**Steps** (each test creates its rows directly and passes plain task dicts):

- [ ] **Step 1: Write the failing tests.**
  - `test_a_task_made_in_google_becomes_a_linked_to_do` (title, description, due, source manual, no workspace; `PullResult.created == 1`).
  - `test_a_task_made_in_google_already_done_becomes_a_done_to_do`.
  - `test_a_blank_titled_task_is_not_made_into_a_to_do`.
  - `test_a_long_title_and_long_notes_are_cut` (Review Focus 5).
  - `test_a_phone_tick_marks_the_to_do_done_with_googles_time`.
  - `test_a_phone_untick_marks_the_to_do_not_done`.
  - `test_an_adopted_tick_stores_the_hash_of_the_changed_to_do` (so the push sends nothing).
  - `test_a_phone_tick_on_a_to_do_ticked_here_too_only_records_the_state`.
  - `test_a_clash_where_both_sides_changed_and_differ_leaves_the_to_do_alone` (Review Focus 1: Google ticked, SurfSense unticked after the last sync).
  - `test_a_task_whose_link_names_a_deleted_to_do_is_not_made_again` (Review Focus 3).
  - `test_an_unlinked_task_is_matched_to_an_unlinked_to_do_of_the_same_title_and_date` (no new to-do; a link; `matched == 1`).
  - `test_a_match_is_one_to_one_lowest_id_first` (two identical to-dos and one task).
  - `test_a_matched_pair_that_differs_in_done_state_leaves_the_push_to_settle_it` (the link's hash is Google's body, so it differs from the to-do's).
  - `test_a_google_task_missing_from_the_list_changes_nothing`.
- [ ] **Step 2: Run and see them fail:** `uv run pytest tests/integration/google_tasks/test_pull.py -v`.
- [ ] **Step 3: Implement `apply_google`** with the signature above in `pull.py`.
- [ ] **Step 4: Run and see them pass.**
- [ ] **Step 5: Commit** `feat(google-tasks): decide what Google's list changes here`.

---

### Task 5: Reading Google in the pass

**Files:**
- Modify: `modules/google_tasks/push.py`, `tests/integration/google_tasks/conftest.py`, `tests/integration/google_tasks/test_push.py`
- Test: `tests/integration/google_tasks/test_two_way.py`

**Interfaces:**
- Consumes: Task 3's `list_tasks`, Task 4's `apply_google`.
- Produces: in `_push`, after `_ensure_list`: `tasks = google.list_tasks(list_id)` then `apply_google(factory, tasks)`, then the snapshot and the push as today. `_snapshot` and `_push_todo` carry `google_done` as well: a successful insert or patch writes `google_done = (body["status"] == "completed")` on the link. `PushResult` is unchanged.
- Fake Google (in `conftest.py`): `GET /lists/{l}/tasks` answers `{"items": [...], "nextPageToken"}` honouring `maxResults`, `pageToken`, and returning a completed task only when `showHidden` and `showCompleted` are true; `FakeGoogle.add_task(list_id, **fields) -> str` makes a task as the phone does; `FakeGoogle.set_status(task_id, status)` ticks or unticks one.

- [ ] **Step 1: Update what the new request changes**, then write the new tests.
  - In `test_push.py`, `test_an_unchanged_todo_makes_no_tasks_request` must now assert no insert, patch or delete (only `GET` requests to `/lists/`), and the rate-limit test's `rate_limit_from` moves from 4 to 5 (the list read is a request).
  - In `test_two_way.py`, each test calls `push_tasks` with the fake:
    - `test_a_task_added_on_the_phone_becomes_a_to_do_and_is_not_pushed_back` (no `POST` or `PATCH` after).
    - `test_a_phone_tick_is_adopted_and_a_later_edit_here_does_not_untick_it`.
    - `test_a_phone_untick_is_adopted`.
    - `test_a_to_do_edited_here_while_ticked_on_the_phone_keeps_the_edit_and_the_push_wins` (Review Focus 1).
    - `test_disconnecting_and_connecting_again_makes_no_duplicates_in_google_or_here` (Review Focus 2: delete the connection and links as `DELETE /google-tasks/connection` does, sign in again, push; counts unchanged on both sides).
    - `test_a_list_longer_than_one_page_is_read_in_full` (more than 100 tasks).
    - `test_a_ticked_and_hidden_task_is_still_read`.
    - `test_a_to_do_deleted_here_is_deleted_in_google_and_not_made_again`.
- [ ] **Step 2: Run and see them fail:** `uv run pytest tests/integration/google_tasks -v`.
- [ ] **Step 3: Implement** the fake's listing and helpers, the `_push` call, and the `google_done` writes.
- [ ] **Step 4: Run `uv run pytest tests/integration/google_tasks tests/unit/google_tasks -q`** and see all pass.
- [ ] **Step 5: Commit** `feat(google-tasks): read Google's list in each pass`.

---

### Task 6: Text, privacy and documents

**Files:**
- Modify: `surfsense_local/frontend/src/features/google-tasks/google-tasks-settings.tsx`, `google-tasks-settings.test.tsx`, the ten catalogs under `surfsense_local/frontend/translations/`, `PRIVACY.md`, `www/content/docs/v2/google-tasks.mdx`, `docs/architecture/google-tasks.md`
- Create: `docs/adr/0097-ticks-and-new-tasks-come-back-from-google-tasks.md`, its row in `docs/adr/README.md`
- Delete: `docs/proposals/google-tasks-two-way.md` (the work has shipped; the README's rule)

**Interfaces:**
- Produces: the English message `google_tasks_settings_body` becomes "Copies your to-do list to a Google Tasks list named SurfSense, so the Tasks widget on your phone can show it. Tasks you add or tick off in Google Tasks come back here too. Other changes you make in Google Tasks are not copied back."

- [ ] **Step 1: Write the failing test.** In `google-tasks-settings.test.tsx`, change `states that the copy goes one way` to `says what comes back from Google`, asserting `/Tasks you add or tick off in Google Tasks come back here too/` and `/Other changes you make in Google Tasks are not copied back/`.
- [ ] **Step 2: Run and see it fail:** `cd surfsense_local/frontend && node_modules/.bin/vitest run --project desktop --tags-filter '!docker' src/features/google-tasks`.
- [ ] **Step 3: Change the message,** run `formatjs extract` to regenerate `en.json`, then translate that one key into the nine other catalogs with the `translate` skill and the tone and glossary it holds. Run `formatjs verify`, `node scripts/check_translations.mjs` from the repo root, and `formatjs compile-folder`.
- [ ] **Step 4: Update the documents.**
  - `PRIVACY.md`: the app reads back the tasks in the SurfSense list, their title, due date, notes and whether each is done, to add new to-dos and mark them done, and keeps them only on the user's machine. Remove "The copy goes one way" and "does not read your tasks back".
  - The user page and `docs/architecture/google-tasks.md`: the pass, the mapping back, the decision table, the new column, Known gaps (delete the duplicate-on-reconnect line, add what remains from the spec's Open section). Table `google_task_links` in `docs/architecture/data-model.md` gains `google_done`, and the migration row `0045`.
  - The new ADR amends [ADR 0096](../../adr/0096-to-dos-reach-the-phone-through-a-one-way-push-to-google-tasks.md): the copy is one way except new tasks and done state, with SurfSense winning a clash; and add a line to 0096's header or a note that it is amended.
- [ ] **Step 5: Run `python scripts/check_docs.py`** (expect `0 problems`), the frontend suites (`vitest run --project desktop --tags-filter '!docker'`, then `--project docker --tags-filter docker`), `tsc -b` and eslint on the touched folders.
- [ ] **Step 6: Commit** `docs(google-tasks): describe the two-way copy`. Delete the proposal in this commit.

---

## Self-Review

- **Spec coverage:** the column and backfill (Task 1); the mapping back, including the due date, cuts and blank title (Task 2); the list read (Task 3); match, done state and create (Task 4); the order in the pass and the push writing `google_done` (Task 5); the Settings text in ten languages, `PRIVACY.md`, the user page, the architecture doc, the ADR and the deleted proposal (Task 6).
- **Types:** `apply_google(factory, tasks, now=None) -> PullResult` is defined in Task 4 and used in Task 5; `list_tasks` in Task 3 and 5; the mapping functions in Task 2 and 4.
- **Existing tests the change touches** are named in Task 5, Step 1.
- **Not in the plan on purpose:** a deploy. That is a separate request.
