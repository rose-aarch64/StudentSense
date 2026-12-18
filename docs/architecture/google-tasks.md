# Google Tasks

SurfSense copies the to-do list into a Google Tasks list named `SurfSense`, so the Tasks widget on an Android phone can show it, and takes back what the user adds or edits there. The user signs in with their own Google OAuth client, and a background pass, on a timer or on request, reads the list and then copies every changed task. A task changed on both sides keeps the later edit. Settings › Google Tasks is the screen, and the routes are `/google-tasks`.

**Code:** [`surfsense_local/backend/modules/google_tasks/`](../../surfsense_local/backend/modules/google_tasks/), [`alembic/versions/0044_google_tasks.py`](../../surfsense_local/backend/alembic/versions/0044_google_tasks.py), [`surfsense_local/frontend/src/features/google-tasks/`](../../surfsense_local/frontend/src/features/google-tasks/)
**Decisions:** [ADR 0096](../adr/0096-to-dos-reach-the-phone-through-a-one-way-push-to-google-tasks.md), [ADR 0097](../adr/0097-ticks-and-new-tasks-come-back-from-google-tasks.md)
**Also:** [to-do list](todos.md), [egress](egress.md), [Docker](docker.md#sign-ins)

## Tables

`google_tasks_connection`, one row, and `google_task_links` ([data model](data-model.md#google_tasks_connection)). The connection holds the user's OAuth client, the encrypted refresh token once signed in, the id of the Google list, whether the timed push is on, and how the last pass went. A link names the Google task a to-do became, with a hash of what was last sent. A link has no foreign key to `todos`: a deleted to-do leaves its link, so the next pass can delete the Google task. That only works because a to-do's id is never reused ([data model](data-model.md#todos)): with a plain integer key SQLite handed the newest deleted id to the next to-do, which then collided with, or inherited, the old link.

## Signing in

The user creates a Desktop-type OAuth client in their own Google Cloud project, turns on the Tasks API, adds the scope `https://www.googleapis.com/auth/tasks`, and enters the client ID and secret in Settings. SurfSense ships no client of its own. The scope is the full one: `tasks.readonly` cannot write, and Google offers no narrower write scope.

| Step | What happens |
|---|---|
| `POST /google-tasks/sign-in` | Needs a saved client (`409 google_client_missing`) and every Google host allowed (`403 egress_disabled`, `purpose: "google_tasks"`). Answers `{authorization_url}` with PKCE (S256), `access_type=offline` and `prompt=consent`. The state and verifier are kept in memory for ten minutes ([`pending_sign_ins.py`](../../surfsense_local/backend/modules/google_tasks/pending_sign_ins.py)), and a state works once. |
| The browser | The screen opens the address through `window.surfsense.openExternal`, or a new tab in a browser. The desktop opens it only if it asks for a code with S256 PKCE and returns to `http://127.0.0.1:<port>/google-tasks/callback` ([`external-url.ts`](../../surfsense_local/electron/src/main/external-url.ts)). |
| `GET /google-tasks/callback` | A Desktop client may redirect to any loopback port with nothing registered. The redirect uses `Settings.browser_port()`, the published port in Docker. The route answers a small page and exchanges the code ([`sign_in.py`](../../surfsense_local/backend/modules/google_tasks/sign_in.py)). A reply with no refresh token is refused. |
| After | The refresh token is stored encrypted, `auto_push` turns on, and the screen, which polls while it waits, shows the connected panel. |

In Docker, Caddy routes `/google-tasks/callback` to the API ([`routes.caddy`](../../docker/surfsense/caddy/routes.caddy)). The path is outside `/api`, so the access service lets it through without a session, as it does the other sign-in callbacks, and the sign-in's own state guards it.

## The mapping

([`mapping.py`](../../surfsense_local/backend/modules/google_tasks/mapping.py))

| SurfSense | Google task |
|---|---|
| `title` | `title` |
| `due_at` | `due`: the date in the board's zone, `America/New_York`, sent as `YYYY-MM-DDT00:00:00.000Z`. Google drops the time of day. None when there is no `due_at`. |
| `subject`, `priority`, `description` | `notes`: the subject, then `high priority` or `low priority` (nothing for medium), then a blank line and the description |
| `done_at` set or not | `status` of `completed` or `needsAction` |

`content_hash` is a SHA-256 of exactly these four fields, so an unchanged to-do sends nothing.

## The pass

([`push.py`](../../surfsense_local/backend/modules/google_tasks/push.py)) `push_tasks(factory)` brings the Google list in line, one request at a time. It records nothing when there is no signed-in connection (`google_not_connected`) or another pass is running (`google_tasks_busy`); a module lock keeps the timer and Sync now from racing.

1. Read the connection and ask `require_google()` about the three hosts, in a session closed before Google is called.
2. Exchange the refresh token for an access token.
3. Check the saved list still exists with one request, which counts a `404` or a `400` as gone (Google answers a list id from another account either way, and documents neither). If it is gone, find a list named `SurfSense` or make one, and drop every link, since they pointed into the old list.
4. Read the whole list (`TasksClient.list_tasks`: `showCompleted` and `showHidden` both true, since a task ticked in Google's own apps is returned only with `showHidden`, 100 to a page), with no session open, and decide what comes back ([below](#what-comes-back)). Reading comes before pushing, so a change made in Google is adopted first and a push cannot undo it.
5. For each to-do: no link means insert; a different hash means patch, and a `404` there, or a `200` with `deleted` set, means the user deleted just that task, so insert it again. Google keeps a deleted task and says so in the answer, which is why both count. Each link is written only after its request succeeded, with `google_done` set to the status it sent.
6. For each link whose to-do is gone, delete the Google task (a `404`, `400` or `410` counts as done) and drop the link. A pass that fails logs its code and Google's answer as a warning from `push.py`.
7. Record `pushed_at` and clear `push_error`, or record the failure code.

A failure records one of `google_token_unreadable`, `google_token_refused` (a refused refresh token, including the 7-day expiry of an app left in Testing), `google_rate_limited` (a `429`, or a `403` with a quota reason), `google_api_disabled` (a `403` saying the Tasks API was never turned on for the project, the likeliest setup mistake, so it does not read as a refused sign-in), `google_unreachable` and `egress_disabled`, and a failed pass is never retried at once. Google's Tasks reference documents neither that a patch with `null` clears a field nor that a reopened task needs `completed` cleared; the client sends both, as the API is known to take them.

## What comes back

([`pull.py`](../../surfsense_local/backend/modules/google_tasks/pull.py)) `apply_google(factory, tasks)` decides everything in one transaction, from the rows as they are then, so a change made in SurfSense while Google was being read counts as a change made here. A Google task is linked if any link row names it, even one whose to-do is gone: the push deletes that task, and reading must not make it a to-do again. Three steps, in order:

1. **Match.** Each unlinked Google task is paired with an unlinked to-do of the same title and the same due date, one to one, lowest to-do id first. This is what stops disconnecting and connecting again from making every to-do twice. The link's hash is that of Google's body, so a difference between the two sides is settled by the push.
2. **Follow Google.** A task whose body hashes differently from its link changed in Google. If the to-do's body still hashes as the link does, only Google changed, and its title, date, notes and done state are adopted. If the to-do changed too, the later edit wins whole: Google's `updated` against the to-do's `updated_at`, a tie going to the to-do. A Google win copies every mapped field onto the to-do ([`adopt_google`](../../surfsense_local/backend/modules/google_tasks/mapping.py)): the date keeps its time of day when the day is the same, the notes lose the subject and priority lines the push added, and `done_at` is Google's `completed` time (or now) or cleared. A to-do win leaves the to-do alone. Either way the link keeps the hash of Google's body, so a to-do that won still differs from the link and the push sends it.
3. **Create.** Each Google task still unlinked becomes a to-do and a link, unless its title is blank. The to-do has `source` manual, no workspace or subject, medium priority, a title cut to 500 characters, the notes as its description cut to 5000, and a due time of 11:59 PM in the board's zone on the task's date, so the date maps back to the same day ([`mapping.py`](../../surfsense_local/backend/modules/google_tasks/mapping.py)). A subtask arrives as an ordinary to-do.

The two clocks are Google's and this machine's, so a machine clock that is off by minutes can hand a close call to the wrong side.

## The timer

([`schedule.py`](../../surfsense_local/backend/modules/google_tasks/schedule.py)) A pass runs one minute after the API starts, then every five minutes, while the API runs and the connection is signed in with `auto_push` on. It is its own entry in the lifespan beside the Canvas refresh, not a licence loop. The timer never asks about a host: a host not allowed records `egress_disabled`.

## Routes

| Method | Route | Does |
|---|---|---|
| `GET` | `/google-tasks/connection` | `connected`, `client_id`, `signed_in`, `auto_push`, `pushed_at`, `push_error` and the `redirect_uri` the sign-in returns to; never a secret |
| `PUT` | `/google-tasks/client` | Saves `{client_id, client_secret}`. A new client ID signs the user out and turns `auto_push` off; the same ID with a new secret keeps the sign-in. |
| `POST` | `/google-tasks/sign-in` | Starts a sign-in, as above |
| `GET` | `/google-tasks/callback` | Where Google returns the browser; answers an HTML page |
| `POST` | `/google-tasks/sync` | Runs a pass now, whatever `auto_push` says, after asking about the hosts as a user action; `409` when not signed in or busy |
| `PATCH` | `/google-tasks/connection` | `{auto_push}`; `409` with no connection |
| `DELETE` | `/google-tasks/connection` | Deletes the secrets and every link; the Google list and its tasks stay |

## The screen

[Settings › Google Tasks](../../surfsense_local/frontend/src/features/google-tasks/google-tasks-settings.tsx) shows a form for the client ID and secret, with the steps and the address Google returns to, until a client is saved. Saved, the panel says whether it is signed in and offers Sign in to Google while it is not. Signed in, it offers Sync now, which says how many tasks it copied and removed, a switch for the timed copy with the time of the last copy or the reason it failed, and Disconnect. A line says what comes back from Google and what does not, and a note says that Disconnect leaves the list in Google.

## Known gaps

- One to-do Google refuses (a `400` on its insert or patch) ends the pass for every later to-do, and Settings shows only `google_unreachable`. The log line names the status but not the request.
- A deletion made in Google is not read back, and a task the user deletes in Google comes back only when its to-do changes here.
- A task is judged whole, not field by field: a phone tick that is later than a title edit made here replaces that edit.
- Notes edited above the subject and priority lines land whole in the description, and settle after one more push.
- A task made in Google has no workspace, subject or priority, and a subtask arrives flat. A task with a blank title waits for one.
- Google keeps no time of day, so a due time of 11:59 PM becomes the date, and a task made in Google gets 11:59 PM.
- Connecting again matches the tasks already in the list to the to-dos by title and due date, and only by those. Two to-dos with the same title and date can pair the wrong way round, which does no harm. A to-do deleted while disconnected comes back from Google, and one whose title or date was edited while disconnected ends up on both sides. A list the user made by hand and named `SurfSense` has its tasks imported as to-dos.
- A change made in Google in the seconds between the read and the push can be overwritten, when that to-do also has an edit waiting to push, since the push sends the whole body.
- A phone untick of a Canvas to-do can be re-ticked by the next Canvas sync ([Canvas](canvas.md)).
- Not verified against live Google: that a task made or ticked in the phone's Tasks app comes back with the fields above, and that `showHidden` returns a ticked one. The reference says so.
- In Docker, the sign-in finishes only in a browser on the host (`localhost` or `127.0.0.1`), since Google accepts a loopback address and no LAN name for a Desktop client. A paste-back, as ChatGPT has, is not built.
- An app left in Testing in Google Cloud signs the user out every seven days. The screen says so, and says to publish the app.
- Not verified against live Google: that a patch with `null` clears a field, that a reopened task needs `completed` cleared, what a deleted task or another account's list answers, and the reasons of a quota or API-off `403`. Each is handled for the answers Google is known or likely to give, and the first real sign-in should confirm them.
- Not verified: whether `https://www.googleapis.com/auth/tasks` is a sensitive scope that needs Google's verification, and whether a personal app in production can run without it.
