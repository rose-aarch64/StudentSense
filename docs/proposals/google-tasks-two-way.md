---
status: proposed
code:
  - surfsense_local/backend/modules/google_tasks/
  - surfsense_local/frontend/src/features/google-tasks/
---

# Google Tasks: ticks and new tasks come back

Draft for approval, 2026-12-03. Amends [ADR 0096](../adr/0096-to-dos-reach-the-phone-through-a-one-way-push-to-google-tasks.md) and [Google Tasks](../architecture/google-tasks.md).

## Intent

The user adds and ticks tasks on their phone, in the Google Tasks widget. Today neither reaches SurfSense, and an edit made in SurfSense afterwards sends a ticked task as not done and unticks it in Google. The user wants a task added in Google to become a to-do, and a tick or an untick made in Google to follow.

## Goals

- A task made in the SurfSense list in Google becomes a to-do, with its title, due date, notes and done state, and stays linked to it.
- A task ticked or unticked in Google marks its linked to-do done or not done on the next pass.
- A to-do the user changed in SurfSense since the last sync is never overwritten by Google.
- A phone tick is never undone by a later push.
- Disconnecting and connecting again makes no duplicates on either side.

## Non-goals

- A title, due date or notes edit made in Google to a task that already has a to-do, or a deletion made in Google.
- A subtask's place under its parent: a subtask arrives as an ordinary to-do.
- Choosing a workspace or subject for a to-do that came from Google.
- A separate switch, a faster timer, or a count of what came back in the screen.

## Anti-goals

- A second to-do for a Google task that already has a link, including a link whose to-do the user deleted.
- Losing a tick that arrived while the user was editing the same to-do.

## Constraints

Checked against [Google's `tasks.list` reference](https://developers.google.com/workspace/tasks/reference/rest/v1/tasks/list) and the Task resource:

- A task completed in Google's own apps is returned only when the request sets `showHidden` as well as `showCompleted`. A task's `status` is `needsAction` or `completed`, and `completed` is an RFC 3339 time.
- A page holds at most 100 tasks, the response carries `items` and `nextPageToken`, and a list may hold 20,000 non-hidden tasks.
- A title is up to 1024 characters and notes up to 8192. A to-do's title is 1 to 500 characters and its description 1 to 5000, enforced by its route, not by the database.
- `due` keeps only a date, sent as that date at 00:00 UTC.
- Google offers no push notification or webhook for tasks, so the timer's polling is the only way.
- The scope SurfSense already holds, `https://www.googleapis.com/auth/tasks`, includes reading. No new sign-in.
- Google's Limited Use rules apply to what is read back. `PRIVACY.md` and the Settings text must say so before this ships.

## Approaches

1. **Read the whole list at the start of each pass, decide everything in one transaction, then push (chosen).** One pass, no new timer, the existing failure codes, and a phone change is adopted before a push could overwrite it.
2. **A faster poll for changes only.** Rejected: a second timer and more requests, and a change would still wait for a poll.
3. **Fetch each linked task on its own.** Rejected: one request per task where a few pages cover the list.

## Design

### What a link remembers

`google_task_links.google_done` (new, from migration `0045`): whether Google had the task done at the last sync, whether SurfSense sent it or saw it. The migration backfills it from each linked to-do's current `done_at`, and leaves it null for a link whose to-do is gone. A push writes it after a successful insert or patch. The link's `content_hash` is the hash of the body Google holds.

### The read step

`TasksClient.list_tasks(list_id)` returns every task of the list as `{id, title, notes, due, status, completed}`, following `nextPageToken`, with `showCompleted` and `showHidden` true and 100 to a page. A task deleted in Google is not returned and is ignored.

The pass reads Google first, with no database session open, then decides everything in one transaction, from the rows as they are then, so a change made in SurfSense while Google was being read counts as a SurfSense change. A Google task is linked if any link row, even one whose to-do is gone, names it.

### The decision, in this order

1. **Match.** Pair each unlinked Google task with an unlinked to-do of the same title and the same due date (both none, or the same date in the board's zone), one to one, lowest to-do id first. A pair gets a link whose `google_done` is Google's state and whose hash is that of Google's body, so a difference between the two sides is then settled by the rules below. This is what stops a reconnect from making duplicates on either side.
2. **Done state, for every linked task.** With `G` as Google's done state, `L` as `google_done` and `D` as whether the to-do is done now:

   | Case | Result |
   |---|---|
   | `G == L` | Google did not change; nothing to read back |
   | `G != L` and `D == L` | adopt Google: set `done_at` to Google's `completed` time, or to now if none, when `G`, and clear it when not `G`; set `google_done = G`; store the hash of the changed to-do so the push does not send it back |
   | `G != L` and `D == G` | both agree: set `google_done = G` |
   | `G != L` and `D != L` and `D != G` | both sides changed and differ: SurfSense wins, nothing is written, and the push sends the to-do |

3. **Create.** Each Google task still unlinked becomes a to-do and a link, unless its title is blank, when it waits for one. The to-do has `source` of manual, no workspace, no subject, medium priority, and:
   - its title cut to 500 characters;
   - its notes, cut to 5000, as its description, so the next push sends the same notes;
   - its due date as 11:59 PM `America/New_York` on that date, so the date maps back to the same day, as a Canvas due time does;
   - `done_at` set from Google's `completed` time if the task is done.

   The link's `google_done` is Google's state and its hash is that of the new to-do's body.

### Order

Find or make the list, read it, decide as above, then run the push as it is today.

### Text and documents

- `google_tasks_settings_body` becomes: "Copies your to-do list to a Google Tasks list named SurfSense, so the Tasks widget on your phone can show it. Tasks you add or tick off in Google Tasks come back here too. Other changes you make in Google Tasks are not copied back." Ten catalogs, through the `translate` skill.
- `PRIVACY.md` says the app reads back the tasks in the SurfSense list, their title, due date, notes and whether each is done, to add new to-dos and mark them done, and keeps them only on the user's machine. It is pushed with the change.
- The user page, the architecture doc and its Known gaps change to match, and the gap about connecting again making duplicates is deleted. A new ADR amends 0096.

## Left to the builder

- How the to-do route stamps `done_at`, and the same stamp for an adopted tick.
- Extending the fake Google with a task listing that includes hidden tasks, and the way a test makes a task in Google.
- Tests: a task made in Google becomes a to-do and is not pushed back; a phone tick and untick adopted; a clash where SurfSense wins; both sides ticked; a blank title skipped; a long title and long notes cut; a due date that maps back to the same day across a daylight-saving change; a subtask arriving flat; a to-do deleted in SurfSense, and one whose link is orphaned, not made again; a reconnect that matches by title and date and makes no duplicates in either direction; a list longer than one page; a hidden completed task still read; the backfill.
- Whether the sync-now answer should carry the count of changes read back; the design says no.

## Open

- Not verified against live Google: that a task made or ticked in the phone's Tasks app comes back with the fields above, and that `showHidden` returns a ticked one. The reference says so, and the first real use settles it.
- A SurfSense list the user made by hand, holding their own tasks, would have those tasks imported as to-dos at the first pass.
- A phone untick of a Canvas to-do can be re-ticked by the next Canvas sync, a gap that already exists in [Canvas](../architecture/canvas.md).
