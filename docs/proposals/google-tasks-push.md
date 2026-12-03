---
status: proposed
code:
  - surfsense_local/backend/modules/google_tasks/
  - surfsense_local/frontend/src/features/google-tasks/
---

# Google Tasks push: design

Draft for approval, 2026-12-03.

## Intent

The user wants to see their SurfSense to-dos on an Android phone, on the home screen. A web page cannot be an Android widget, and Chrome PWAs have no widget support on Android. The Google Tasks app does have a home-screen List widget that can show one task list. SurfSense will push its to-dos into a dedicated Google Tasks list, one way, so the widget shows them.

## Goals

- Every task in `todos` appears in a Google Tasks list named `SurfSense`, with its title, due date, notes and done state.
- The push runs on a timer and on demand, with no user action after the first sign-in.
- Nothing reaches Google until the user has signed in and allowed Google's hosts in Settings > Network.
- A failure is shown in Settings with a reason code, and never changes a task.

## Non-goals

- Pulling anything from Google. Ticking a task on the phone does not change SurfSense. Settings says so.
- Google Calendar events. Calendar has no to-do items, and this change does not touch it.
- Showing which Google account is signed in. Reading it needs extra scopes. The task list's existence is the confirmation.
- Pushing to any list other than the one SurfSense made.
- Sign-in from another device on a LAN against a Docker install (see Constraints).

## Anti-goals

- Deleting or editing a Google task SurfSense did not make.
- Sending anything that is not in the mapping below, such as chats or documents.
- Failing a sync halfway and leaving the link table disagreeing with Google in a way the next pass cannot repair.

## Constraints

Verified in this session against Google's pages or search results, unless marked otherwise.

- **Scope.** Writing needs `https://www.googleapis.com/auth/tasks`. `tasks.readonly` cannot write. No narrower write scope was found.
- **Due dates are date-only.** The Tasks API drops the time of `due`, and the value is stored as 00:00 UTC. The date sent must be the user's local date, or a late-evening due time lands on the wrong day. The to-do board already works in `America/New_York` (`modules/todos/board/layout.py`), so the push uses the same zone.
- **Quota.** 50,000 requests a day. The link hash keeps a steady-state pass to the few tasks that changed.
- **Refresh tokens.** An OAuth app left in "Testing" status gets refresh tokens that expire after 7 days. Forum posts, not Google's official page, are the source. A token issued during Testing may keep the limit after publishing, so the user signs in again after publishing.
- **Redirect URIs.** A Google web-type client needs `https` redirects and bans raw IPs, with a localhost exception. A Desktop-type client may redirect to `http://127.0.0.1:<port>` with no registration, and Google says to use PKCE. So the sign-in uses a Desktop client with a loopback redirect. A Docker install reached from another device on a LAN name cannot finish this sign-in. The user signs in from the host machine. This matches the known gap already documented for ChatGPT in `docs/architecture/docker.md`.
- **Unverified.** Whether `auth/tasks` is a sensitive scope, and whether a personal "In production" app can run unverified. The user finds out on their Google Cloud consent screen when they add the scope. The build does not depend on the answer, but Settings tells the user what to expect.
- **Network consent.** Nothing leaves the machine until the host is allowed (`modules/egress/service.py`, `require()`), and a background pass never asks, it records `egress_disabled`.
- **Secrets.** The client secret and refresh token are stored encrypted with `shared/secrets.py`, as `canvas_connection` stores its token. No route returns either.

## Approaches considered

1. **A `google_tasks` module shaped like `canvas`, with an in-app sign-in (chosen).** Most code, works like the closest existing feature, and the sign-in is one button.
2. **Paste a refresh token into Settings.** Skips the sign-in flow. Rejected: no recovery when the token dies, and awkward for anyone but a developer.
3. **Skip Google and read SurfSense from the phone's browser.** Free and two-way, but no widget and no notifications. The user chose a widget.
4. **Tasker or KWGT pulling JSON from SurfSense.** Needs a new token route, Tailscale for use away from home, and two third-party apps. Rejected in favour of the native Google widget.

## Design

### Parts

```mermaid
flowchart LR
  S[Settings: Google Tasks] --> C[google_tasks_connection]
  T[todos] --> P[push pass]
  C --> P
  P -->|egress.require| G[tasks.googleapis.com]
  P --> L[google_task_links]
  X[schedule: 1 min after start, then every 15 min] --> P
  S -->|Sync now| P
```

Code lives in `surfsense_local/backend/modules/google_tasks/`, one responsibility per file: `models.py`, `router.py`, `sign_in.py`, `client.py`, `mapping.py`, `push.py`, `schedule.py`. The schedule is its own entry in the API lifespan beside `refreshing_periodically` in `api/main.py`. The screen lives in `surfsense_local/frontend/src/features/google-tasks/`, modelled on `features/canvas/`.

### Tables (migration `0044_google_tasks.py`)

- `google_tasks_connection`, one row (`CHECK id = 1`): `client_id`, `client_secret_ciphertext`, `refresh_token_ciphertext`, `list_id`, `auto_push` (bool), `pushed_at`, `push_error`, `created_at`, `updated_at`.
- `google_task_links`: `todo_id` (primary key, no foreign key), `google_task_id`, `content_hash`, `updated_at`. There is no foreign key and no cascade, so deleting a to-do leaves its link behind for the next pass to find.

### Sign-in

The user creates a Desktop-type OAuth client in their own Google Cloud project, enables the Tasks API, adds the Tasks scope, and enters the client ID and secret in Settings. SurfSense runs the authorization-code flow with PKCE, `access_type=offline` and `prompt=consent`, with `http://127.0.0.1:<port>/google-tasks/callback` as the redirect. In Docker the port is the published one, routed to the API the way the ChatGPT callback is. Settings shows the exact redirect, and the steps for creating the client.

### The mapping

| SurfSense | Google task |
|---|---|
| `title` | `title` |
| `due_at` | `due`: the date in `America/New_York`, sent as `YYYY-MM-DDT00:00:00.000Z`; none when `due_at` is null |
| `subject`, `priority`, `description` | `notes`: a first line of the subject, and the priority when it is not `medium`, then a blank line and the description |
| `done_at` set | `status: completed` |
| `done_at` null | `status: needsAction` |

`content_hash` is a hash of exactly these four mapped fields. Its input is the mapping's output, so a change to the mapping re-pushes everything once, which is intended.

### A pass (`push.py`)

1. Read the connection. Stop with no request if there is none, or if the pass was not asked for and `auto_push` is off.
2. Call `egress.require()` for `accounts.google.com`, `oauth2.googleapis.com` and `tasks.googleapis.com`. A refusal records `egress_disabled` and stops.
3. Exchange the refresh token for an access token. `invalid_grant` records `google_token_refused`.
4. Find or create the list named `SurfSense`, and store its id. If a later call to it returns `404`, the user deleted it: create it again and clear every link.
5. For each to-do: no link means insert and store the link; a link whose hash differs means patch; an equal hash means nothing. Run requests one at a time.
6. For each link whose to-do no longer exists: delete the Google task, treating `404` as success, then drop the link.
7. Record `pushed_at` and clear `push_error`, or record the failure code. A `429` or a rate-limit `403` stops the pass and waits for the next. A failed pass is never retried at once.

Database work happens in short sessions of its own, and Google is called with no session open, as the Canvas refresh does. One lock serialises passes, so Sync now and the timer cannot overlap.

### Routes

| Route | Does |
|---|---|
| `GET /google-tasks/connection` | `connected`, `auto_push`, `pushed_at`, `push_error`; never a secret |
| `PUT /google-tasks/client` | stores the client ID and secret |
| `POST /google-tasks/sign-in` | starts the sign-in, returns the URL to open |
| `GET /google-tasks/callback` | where the browser returns, finishes the sign-in |
| `POST /google-tasks/sync` | runs one pass now |
| `PATCH /google-tasks/connection` | sets `auto_push` |
| `DELETE /google-tasks/connection` | disconnects, deleting the stored secrets and links; the Google list stays |

### Error codes shown in Settings

`google_token_unreadable`, `google_token_refused`, `google_unreachable`, `egress_disabled`, `google_rate_limited`. The text for `google_token_refused` mentions the 7-day expiry for apps in Testing.

### The screen

A Settings section like Canvas's: client form, Connect, a connected panel with the last push time or the error, an auto-push switch, Sync now, and Disconnect. A line says the sync is one way. Interface text goes through the `translate` skill.

## Calls I made, for you to check

1. `auto_push` is on after a successful sign-in, unlike Canvas, where it starts off. Signing in is the consent, and the user wants the widget to stay current.
2. Interval of 15 minutes, first pass 1 minute after the API starts.
3. Priority is written to notes only when it is not `medium`.
4. Deleting a to-do deletes its Google task. Disconnecting leaves the Google list and tasks in place.
5. No account email is shown.
6. Canvas-made tasks are pushed like any other.

## Left to the builder

- Confirm how `due_at` is read (stored without a zone, treated as UTC by the board) in `todos/board/layout.py`, and reuse its zone helper.
- The exact Caddy route for the callback in Docker, following the ChatGPT precedent.
- Whether a decision record is warranted for one-way push to a third party.
- Tests, with a fake Google transport: the mapping (including a 11:59 PM Eastern due time and a DST boundary), skip-when-unchanged, orphan deletion, list recreated after `404`, `invalid_grant`, refused egress, and the overlap lock.
- Docs: `docs/architecture/google-tasks.md`, plus `data-model.md` and `egress.md`, in the same change.

## Open questions

- Whether `auth/tasks` needs Google verification, answered by the user's consent screen during the build.
- Whether the user's phone shows the Tasks widget's list switcher as expected. Unverified, since only the help pages were read.
