# Google Tasks

SurfSense copies the to-do list, one way, into a Google Tasks list named `SurfSense`, so the Tasks widget on an Android phone can show it. The user signs in with their own Google OAuth client, and a background pass copies every task on a timer or on request. Nothing is read back from Google. Settings › Google Tasks is the screen, and the routes are `/google-tasks`.

**Code:** [`surfsense_local/backend/modules/google_tasks/`](../../surfsense_local/backend/modules/google_tasks/), [`alembic/versions/0044_google_tasks.py`](../../surfsense_local/backend/alembic/versions/0044_google_tasks.py), [`surfsense_local/frontend/src/features/google-tasks/`](../../surfsense_local/frontend/src/features/google-tasks/)
**Decisions:** [ADR 0096](../adr/0096-to-dos-reach-the-phone-through-a-one-way-push-to-google-tasks.md)
**Also:** [to-do list](todos.md), [egress](egress.md), [Docker](docker.md#sign-ins)

## Tables

`google_tasks_connection`, one row, and `google_task_links` ([data model](data-model.md#google_tasks_connection)). The connection holds the user's OAuth client, the encrypted refresh token once signed in, the id of the Google list, whether the timed push is on, and how the last pass went. A link names the Google task a to-do became, with a hash of what was last sent. A link has no foreign key to `todos`: a deleted to-do leaves its link, so the next pass can delete the Google task.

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
4. For each to-do: no link means insert; a different hash means patch, and a `404` there, or a `200` with `deleted` set, means the user deleted just that task, so insert it again. Google keeps a deleted task and says so in the answer, which is why both count. Each link is written only after its request succeeded.
5. For each link whose to-do is gone, delete the Google task (a `404` counts as done) and drop the link.
6. Record `pushed_at` and clear `push_error`, or record the failure code.

A failure records one of `google_token_unreadable`, `google_token_refused` (a refused refresh token, including the 7-day expiry of an app left in Testing), `google_rate_limited` (a `429`, or a `403` with a quota reason), `google_api_disabled` (a `403` saying the Tasks API was never turned on for the project, the likeliest setup mistake, so it does not read as a refused sign-in), `google_unreachable` and `egress_disabled`, and a failed pass is never retried at once. Google's Tasks reference documents neither that a patch with `null` clears a field nor that a reopened task needs `completed` cleared; the client sends both, as the API is known to take them.

## The timer

([`schedule.py`](../../surfsense_local/backend/modules/google_tasks/schedule.py)) A pass runs one minute after the API starts, then every fifteen minutes, while the API runs and the connection is signed in with `auto_push` on. It is its own entry in the lifespan beside the Canvas refresh, not a licence loop. The timer never asks about a host: a host not allowed records `egress_disabled`.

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

[Settings › Google Tasks](../../surfsense_local/frontend/src/features/google-tasks/google-tasks-settings.tsx) shows a form for the client ID and secret, with the steps and the address Google returns to, until a client is saved. Saved, the panel says whether it is signed in and offers Sign in to Google while it is not. Signed in, it offers Sync now, which says how many tasks it copied and removed, a switch for the timed copy with the time of the last copy or the reason it failed, and Disconnect. A line says the copy goes one way and that Disconnect leaves the list in Google.

## Known gaps

- The copy is one way. A task ticked, edited or deleted in Google is not read back, and a task the user deletes in Google comes back only when its to-do changes here.
- Google keeps no time of day, so a due time of 11:59 PM becomes the date.
- Disconnecting leaves the `SurfSense` list in Google, and connecting again inserts every to-do a second time into it. The user deletes the list in Google first.
- In Docker, the sign-in finishes only in a browser on the host (`localhost` or `127.0.0.1`), since Google accepts a loopback address and no LAN name for a Desktop client. A paste-back, as ChatGPT has, is not built.
- An app left in Testing in Google Cloud signs the user out every seven days. The screen says so, and says to publish the app.
- Not verified against live Google: that a patch with `null` clears a field, that a reopened task needs `completed` cleared, what a deleted task or another account's list answers, and the reasons of a quota or API-off `403`. Each is handled for the answers Google is known or likely to give, and the first real sign-in should confirm them.
- Not verified: whether `https://www.googleapis.com/auth/tasks` is a sensitive scope that needs Google's verification, and whether a personal app in production can run without it.
