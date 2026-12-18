# To-do list

A list of tasks with a due date and a checkbox, across every workspace. The user writes tasks, and [Canvas](canvas.md) makes one for each assignment. [Google Tasks](google-tasks.md) can copy the list to a phone. On a desktop width the list is a panel above Studio in the right column; the sidebar's To-do row opens the same list in a dialog, which a phone uses. Its routes are `/todos`.

**Code:** [`surfsense_local/backend/modules/todos/`](../../surfsense_local/backend/modules/todos/), [`alembic/versions/0037_todos.py`](../../surfsense_local/backend/alembic/versions/0037_todos.py), [`surfsense_local/frontend/src/features/todos/`](../../surfsense_local/frontend/src/features/todos/) (`todo-panel.tsx`, `todo-dialog.tsx`), [`right-panel.tsx`](../../surfsense_local/frontend/src/features/dashboard/right-panel.tsx), [`sidebar-footer.tsx`](../../surfsense_local/frontend/src/features/dashboard/sidebar-footer.tsx)

## The table

`todos`, one row per task ([data model](data-model.md#todos)). A task belongs to a workspace or to none; deleting a workspace deletes its tasks, as it deletes its documents. `source` is `manual` or `canvas`. `source_key` is how a source finds a task it made again, and is unique with `source`; manual tasks have no key and may repeat. A task also has an optional `subject`, a free-text label such as `World/Peace in the pacific` (the `/` means nothing), a `priority` of `low`, `medium` or `high` that defaults to `medium`, and an optional `description`.

## Routes

| Route | Does |
|---|---|
| `GET /todos` | every task, or those of `workspace_id`, or only open (`done=false`) or done ones. Open tasks come first, soonest due first, then undated ones, then done ones |
| `POST /todos` | adds a task: `title` (1 to 500 characters after trimming), optional `due_at` (a year from 1970 to 2100, else `422`: a half-typed date box gives year 1, which Google Tasks refuses and which stopped every sync), optional `workspace_id`, optional `subject` (1 to 200 characters after trimming), `priority` and optional `description` (1 to 5000). A blank subject or description is `422`, so clients send none. A workspace that does not exist is `404` |
| `PATCH /todos/{id}` | changes only the fields named: `title`, `due_at`, `subject` and `description` (null clears each), `priority` (never null) and `done`. Checking stamps `done_at`; unchecking clears it |
| `DELETE /todos/{id}` | deletes it; a second delete is `404` |
| `GET /todos/board` | every task in its section ([the board](#the-board)) |

A task's `done` is `done_at` being set, computed on read. Overdue and due-soon are not stored.

## The board

Order is derived, never stored: each `GET /todos/board` sorts every task into a section from its dates and the clock, in [`layout.py`](../../surfsense_local/backend/modules/todos/board/layout.py). Today is worked out in one zone, `America/New_York`, since Canvas stores due times in UTC, where 11:59 PM falls on the next day. Weeks run Sunday to Saturday, and this week is today through the coming Saturday. The first rule that matches wins.

| Section | Holds |
|---|---|
| Done | finished, newest first |
| No due date | in the order added |
| Overdue | due before today, oldest first |
| This week | one header per day from today through Saturday, empty days too, today marked |
| Next week, In two weeks | the next two Sunday-to-Saturday weeks, soonest first |
| Later | anything past those |
| Older | not shown: more than 7 days late, or finished over 30 days ago |

Same-day tasks keep the order they were added in. Older tasks are set aside, never deleted: the dialog offers "Show N older". Priority does not change the order. The Today window reads the same sections ([Today](today.md)).

## Who owns what

A person's tasks are theirs alone. A task [Canvas](canvas.md#tasks) made has its title overwritten by each sync, and its due date too until the user changes it. It keeps the subject, priority and description the user gave it. A due date counts as changed when a `PATCH` sends a different `due_at`, or when [Google Tasks](google-tasks.md) brings a different date back; the task's `due_edited` flag is then set and never cleared, so Canvas moving the deadline later no longer reaches that task. A `PATCH` that sends the same date back, as the edit form does on every save, sets nothing. The sync gives a task a subject, `Course/Group`, only while it has none ([Canvas](canvas.md#tasks)). It may be marked done when the assignment is handed in, and never has a check taken away. A task the user deletes stays deleted.

## The screen

On a desktop width, [`todo-panel.tsx`](../../surfsense_local/frontend/src/features/todos/todo-panel.tsx) puts the list at the top of the right column, above Studio, as `RightPanel`'s `todos` slot: the dialog's add box and sections, with a chevron on its heading that folds it to that line and gives Studio the column. The fold is saved in `localStorage` (`TODO_PANEL_KEY`, beside the right panel's own choice). Studio folds the same way, from an arrow on its own heading (`STUDIO_PANEL_KEY`, drawn by [`panel-collapse-button.tsx`](../../surfsense_local/frontend/src/features/dashboard/panel-collapse-button.tsx) for both), and only while the to-do panel is there to share the column, so the phone's Studio sheet has no arrow. Folding either leaves the other the whole column; both folded leaves two heading lines. Each open half takes half the column and scrolls on its own. An inspected citation or artifact replaces the whole column, panel included, and Studio's phone sheet (which renders `RightPanel` without `todos`) has no panel. In Docker's browser the corner "Hide right panel" toggle sits on the to-do heading, the column's top line. The panel and the dialog share one `["todos"]` query, so a change in either shows in both. The Today page does not use that query: it rereads its day each time it opens.

The sidebar's To-do row, under Chats, opens a dialog ([`todo-dialog.tsx`](../../surfsense_local/frontend/src/features/todos/todo-dialog.tsx)): a box to add a task with an optional due date and time, subject, priority and description, then the board's sections, each row a checkbox named by its title, its subject as a tag, a "High priority" mark, a one-line description, its due date and, when it is not 11:59 PM, its time, and edit and delete buttons. The shared date and time boxes are in [`due-fields.tsx`](../../surfsense_local/frontend/src/features/todos/due-fields.tsx). Edit opens [`edit-todo-dialog.tsx`](../../surfsense_local/frontend/src/features/todos/edit-todo-dialog.tsx). The subject boxes suggest subjects already in use. The add form leaves a blank subject, a blank description and the default priority out of the request. Overdue is open and Done is closed, each with a count; empty sections are hidden. The time box starts at 11:59 PM and is read on the user's clock, so a day picked with no time change is due at the end of it. Every change refetches the board, since the server owns its order, so a task just checked moves to Done.

## Known gaps

- The screen lists every task together. It does not filter by workspace or name a task's workspace.
- Nothing pushes changes to an open screen; it refetches after its own changes and when opened.
- No reminders, repeating tasks or sub-tasks, and the agent has no tool to read or add tasks.
