# ADR 0097: Ticks and new tasks come back from Google Tasks, and SurfSense wins any difference

- **Status:** Accepted
- **Date:** 2026-12-03
- **Amends:** [ADR 0096](0096-to-dos-reach-the-phone-through-a-one-way-push-to-google-tasks.md), which made the copy one way
- **Source:** maintainer decision, 3 Dec 2026 (no permalink)

## Context

ADR 0096 copied the to-do list to Google Tasks and never read it back, so a task ticked in the phone's widget stayed open in SurfSense, and an edit made in SurfSense afterwards sent it as not done and unticked it in Google. The user mainly ticks tasks on the phone, and also adds some there.

## Decision

- **Only two things come back:** a task made in the SurfSense list becomes a to-do, and a tick or untick made in Google marks its to-do done or not done. A title, date or notes edit, or a deletion, made in Google does not come back.
- **Read first, then push**, in the same pass: the whole list is read with hidden tasks included, and everything is decided in one transaction. No new timer, switch or sign-in.
- **A link remembers what Google last showed** (`google_done`), so a change in Google is told from one made here.
- **SurfSense wins.** A tick is adopted only when the to-do still matches what Google last showed. Every other field keeps pushing as before.
- **A new to-do is an ordinary one.** It has no workspace, subject or non-default priority, its due date is 11:59 PM on the task's date in the board's zone, and its title and notes are cut to what the to-do route allows.
- **Connecting again matches before it creates.** Unlinked tasks and unlinked to-dos of the same title and due date are paired one to one, so what still matches is not made twice on either side. This closes most of the duplicate gap ADR 0096 left; a to-do changed or deleted while disconnected can still come back or be repeated.
- **A to-do's id is never reused** (`AUTOINCREMENT`, revision 0046). A link names a to-do by id and can outlive it, and SQLite would otherwise hand the newest deleted id to the next to-do, stalling the sync or moving the link onto an unrelated to-do. The review of this change found it.

## Alternatives rejected

- **A faster poll for ticks.** A second timer and more requests; Google offers no webhook for tasks.
- **A fetch per linked task.** One request per task where a few pages cover the list.
- **Google winning a difference.** The user's edits in SurfSense are the record, and the push must not be a way to lose them.

## Consequences

- The privacy policy and the Settings text say what is read back, and the Google scope the app already holds covers it.
- A list the user made by hand and named `SurfSense` has its tasks imported as to-dos at the first pass.
- Two to-dos with the same title and date can pair the wrong way round at a reconnect, which does no harm.
