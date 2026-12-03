# Today page and persona

A chat outside every workspace where the user asks about their day and gets what is due, what is overdue and a suggested order, asks questions that span their workspaces (a policy, an email address, office hours), and can be taken to a workspace with sources ticked or opened. It is the workspace chat itself, pointed at a hidden workspace. A persona is a text box in Settings that shapes how the models talk. Today is a row in the sidebar's main nav, above To-do. The API's routes are `/today` and `/persona`.

**Code:** [`surfsense_local/backend/modules/today/`](../../surfsense_local/backend/modules/today/), [`surfsense_local/backend/modules/persona/`](../../surfsense_local/backend/modules/persona/), [`surfsense_local/frontend/src/features/today/`](../../surfsense_local/frontend/src/features/today/), [`surfsense_local/frontend/src/features/persona/`](../../surfsense_local/frontend/src/features/persona/)
## Today

`GET /today/day?now=` returns the day as text, for the top of the page. It reads every unfinished task with its workspace's name ([`open_tasks.py`](../../surfsense_local/backend/modules/today/open_tasks.py)) and writes the day as text ([`picture.py`](../../surfsense_local/backend/modules/today/picture.py)) in the to-do board's own sections ([the board](todos.md#the-board)): the date, then overdue, due today, later this week, next week, in two weeks, and undated. Each task shows its subject in brackets after the title, and `high priority` when it is. Later, older and finished tasks are left out. Times are Eastern, the board's zone.

### The hidden workspace

The chat is a thread of a workspace that has `hidden = true` ([`workspace.py`](../../surfsense_local/backend/modules/today/workspace.py)), named `Today` and made by `GET /today/workspace` on first use, which returns it as any workspace. The flag is `workspaces.hidden` from `0043`. Every listing a person sees skips hidden workspaces: `GET /workspaces`, the first-run seed, a Canvas sync's adoption of a workspace named for a course, and the names the model can switch to. The workspace has no sources of its own, so its thread mirror is empty and its scope is every source of nothing; the thread is saved, streamed and cited as any chat is.

### The page

The app has no router, so Today is a view the dashboard shows in place of the workspace ([`today-page.tsx`](../../surfsense_local/frontend/src/features/today/today-page.tsx)). The sidebar's Today row opens it; Back, or a click on a workspace in the rail, returns. The page frames the day's text above the workspace chat window, which `WorkspaceDashboard` renders alone for the hidden workspace: no sources panel, Studio or detail panel. The conversation is a saved thread, so leaving and coming back, or a restart, keeps it. The page asks for the hidden workspace only once it is opened.

### What the agent can do

The thread's agent has four tools that no other thread is offered or can call: a call from another thread is refused in a sentence naming the Today chat ([`tool.py`](../../surfsense_local/backend/modules/agent/tool_endpoint/tool.py) `today_only`, [`offered_tools.py`](../../surfsense_local/backend/modules/agent/tool_endpoint/offered_tools.py)).

| Tool | Does |
|---|---|
| `search_all_sources` | ranks the ready sources of every visible workspace together, five passages at most, each labelled with its workspace |
| `read_any_source` | reads one ready source's text, from any workspace, to 30,000 characters |
| `list_open_todos` | the day as text, as above |
| `go_to_workspace` | takes the page to a workspace, with `titles` or `all` to tick sources and `open` to show one in the preview |

A note, `today_note.py`, goes to the agent with each turn of this thread, on both opencode and Claude Code, telling it what the chat is for and never to invent a task, an email address or a time. A new tool's text is the model's only guide to it.

`go_to_workspace` names its workspace and sources by the user's own words, never an id. [`resolve_actions.py`](../../surfsense_local/backend/modules/today/resolve_actions.py) turns the words into ids:

- A workspace matches by its whole name first, ignoring case, else by the one workspace whose name holds the words.
- A source matches by its title among the usable sources of the named workspace, or of every workspace when none is named: a whole title wins over longer ones; anything else with more than one match is ambiguous. Usable is [the agent tools' rule](agent.md#surfsenses-tools): ready, in the workspace, not in a trashed or deleting folder.
- `select_sources` needs a workspace, and every title it lists must resolve, or nothing is ticked. With `all` it needs only the workspace.
- An ambiguous, missing or unusable name makes no action. A sentence naming up to five candidates, as `title (workspace)`, is added to the reply's text.

The tool sends one `ui-action` frame, `go_to_workspace`, holding every step, so the page has them all before it leaves the chat. The page applies the steps by saving what each asks into the per-workspace browser storage the dashboard reads when a workspace mounts, the ticks and the source preview, then showing the last step's workspace ([`apply-actions.ts`](../../surfsense_local/frontend/src/features/today/apply-actions.ts)). Nothing waits on a mount. A refused name makes no frame, and the tool's answer lists the real workspaces.

## Persona

One file, `persona.md` in the data folder, read by `GET /persona` and replaced by `PUT /persona`. An empty text deletes the file. Text over 20,000 characters is refused. [`with_persona`](../../surfsense_local/backend/modules/persona/apply.py) appends it to the instruction of a Basic (Q&A) chat turn, of Today and of the agent, after a line saying it sets tone only. The agent's instructions come from `agent_prompt()`, which both engines read: each turn rewrites opencode's configuration from it, so an edit reaches opencode and Claude Code on the next turn ([agent](agent.md#the-configuration)). The edit box is Settings › Persona.

The agent can have its own, a second file `agent-persona.md` read by `GET /persona/agent` and replaced by `PUT /persona/agent`, with the same rules. `agent_prompt()` appends it in place of `persona.md` when it exists, and falls back to `persona.md` when it does not, so nothing changes until one is saved. It is a separate file because the agent's prompt is about 12,000 tokens before the persona, and a small local model dropped a long persona on source-reading replies; a short one is followed better there ([agent](agent.md#the-configuration)). Basic chat and Today never read it. Its box is under the persona's, in Settings › Persona.

## Known gaps

- Today cannot add, move or finish a task.
- Only tasks are read. Canvas announcements and pages are not.
- A citation in the Today chat opens nothing: the chat-only layout has no detail panel to show it in.
- Cross-workspace search ranks each workspace's passages by score and blends them, so a score is only as comparable across workspaces as the embedding model makes it. It has not been tried on a large library.
- Emails and office hours are found only if the documents that hold them are sources. The Canvas sync does not store them.
- `go_to_workspace` and the tools exist only for the agent engines: a plain chat thread cannot be the Today chat.
- Opening Today unmounts the workspace, so an unsent message in its composer is lost. Its ticks and open chat are kept in the browser's storage; whether a reply still being written survives the unmount has not been checked.
- The Today chat has not been run against a real model; its tools are tested through the tool endpoint, and the page through stand-ins.
