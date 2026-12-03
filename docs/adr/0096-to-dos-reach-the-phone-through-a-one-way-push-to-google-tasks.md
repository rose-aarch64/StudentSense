# ADR 0096: To-dos reach an Android phone through a one-way push to Google Tasks, signed in with the user's own OAuth client

- **Status:** Accepted, amended by [ADR 0097](0097-ticks-and-new-tasks-come-back-from-google-tasks.md), which lets ticks and new tasks come back
- **Date:** 2026-12-03
- **Source:** maintainer decision, 3 Dec 2026 (no permalink)

## Context

The user wants their to-do list on an Android phone, as a home-screen widget. A web page cannot be an Android widget, and Chrome has no widget support for installed web apps on Android. The Google Tasks app has a resizable list widget that shows one list.

SurfSense ships no OAuth client of its own, and nothing on a server runs for it after 27 Nov 2026 ([ADR 0092](0092-surfsense-is-free-and-licensing-is-off.md)).

## Decision

- **Push, one way.** SurfSense copies every to-do into a Google Tasks list named `SurfSense`. It never reads from Google, so there is no conflict to resolve.
- **The user's own OAuth client.** A Desktop-type client the user makes in their own Google Cloud project, entered in Settings, with the full `tasks` scope, since no narrower write scope exists. A Desktop client redirects to a loopback port with nothing registered, which a LAN address cannot do for a web client.
- **A module of its own, not a plugin.** The plugin gateway signs in to MCP servers for the agent. This copy runs with nobody there, on a timer, and is no tool of the agent's.
- **Only the SurfSense list is touched.** Tasks are matched through a link table and a hash of what was sent. The user's other Google lists are left alone.
- **Consent as everywhere.** Three Google hosts, asked about together under `purpose: "google_tasks"`; the timer never prompts.

## Alternatives rejected

- **A paste-in refresh token.** Smaller, but it has no way to recover when the token dies.
- **SurfSense's phone browser view, or a widget app reading SurfSense's API.** The first has no widget. The second needs a new token route, a VPN or LAN reach, and two third-party apps.
- **Timed Google Calendar events.** They keep the time of day but fill the calendar.

## Consequences

- Edits made in Google Tasks are lost to SurfSense, and the due time of day is lost to Google.
- Connecting again after disconnecting duplicates tasks unless the Google list is deleted first.
- An app left in Testing signs the user out every seven days, and whether the scope needs Google's verification is not settled.
