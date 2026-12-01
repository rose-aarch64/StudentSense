# Today page and persona

A page outside every workspace where the user asks about their day and gets what is due, what is overdue and a suggested order, and where the model can take them to a workspace, set which sources are ticked or open a source. A persona is a text box in Settings that shapes how the models talk. Today is a row in the sidebar's main nav, above To-do. The API's routes are `/today` and `/persona`.

**Code:** [`surfsense_local/backend/modules/today/`](../../surfsense_local/backend/modules/today/), [`surfsense_local/backend/modules/persona/`](../../surfsense_local/backend/modules/persona/), [`surfsense_local/frontend/src/features/today/`](../../surfsense_local/frontend/src/features/today/), [`surfsense_local/frontend/src/features/persona/`](../../surfsense_local/frontend/src/features/persona/)
## Today

`GET /today/day?now=` returns the day as text, for the top of the page. `POST /today/ask` takes the question, the user's local time with its zone, and the conversation so far. It reads every unfinished task with its workspace's name ([`open_tasks.py`](../../surfsense_local/backend/modules/today/open_tasks.py)) and writes the day as text ([`picture.py`](../../surfsense_local/backend/modules/today/picture.py)) in the to-do board's own sections ([the board](todos.md#the-board)): the date, then overdue, due today, later this week, next week, in two weeks, and undated. Later, older and finished tasks are left out. Times are Eastern, the board's zone.

The picture, the workspaces' names and the persona follow a short instruction in the system message. The selected chat model answers in one reply, not streamed. A `409` says no chat model is selected; a `503` says the selected one is being deleted, which the page reports as a failed answer rather than as no model. The page reads the task list and never writes it. The conversation lives above the workspace in the dashboard and is sent whole with each question, as words only, so leaving the page and coming back keeps it and a restart forgets it.

### The page

The app has no router, so Today is a view the dashboard shows in place of the workspace ([`today-page.tsx`](../../surfsense_local/frontend/src/features/today/today-page.tsx)). The sidebar's Today row opens it; Back, or a click on a workspace in the rail, returns. It shows the day's text, the conversation, the quick question "What's going on today?" until the first turn, and under a reply one muted line for each thing that reply did on screen. A question that fails is taken back out of the conversation, since two user turns in a row would break some chat templates. A reply that arrives after the person pressed Back is shown in the conversation and not acted on: it would move them, or tick sources in a workspace that has already read its ticks. On a phone the page sizes itself to the visible height, as the workspace does, so the keyboard does not cover the box.

### What the model can do

The model is asked for one constrained reply, `json_schema` on the generator's `chat`: `{"text", "actions"}` ([`reply_schema.py`](../../surfsense_local/backend/modules/today/reply_schema.py)). An action is `switch_workspace`, `select_sources` or `open_document`, and names its workspace and its sources by the user's own words, never an id. [`resolve_actions.py`](../../surfsense_local/backend/modules/today/resolve_actions.py) turns the words into ids:

- A workspace matches by its whole name first, ignoring case, else by the one workspace whose name holds the words.
- A source matches by its title among the usable sources of the named workspace, or of every workspace when none is named: a whole title wins over longer ones; anything else with more than one match is ambiguous. Usable is [the agent tools' rule](agent.md#surfsenses-tools): ready, in the workspace, not in a trashed or deleting folder.
- `select_sources` needs a workspace, and every title it lists must resolve, or nothing is ticked. With `all` it needs only the workspace.
- An ambiguous, missing or unusable name makes no action. A sentence naming up to five candidates, as `title (workspace)`, is added to the reply's text.

A reply that does not parse (llama.cpp can answer a `json_schema` request unconstrained after a `400`) is shown as it came, with no actions.

The page applies the resolved actions by saving what each asks into the per-workspace browser storage the dashboard reads when a workspace mounts, the ticks and the source preview, then showing the last action's workspace ([`apply-actions.ts`](../../surfsense_local/frontend/src/features/today/apply-actions.ts)). Nothing waits on a mount.

## Persona

One file, `persona.md` in the data folder, read by `GET /persona` and replaced by `PUT /persona`. An empty text deletes the file. Text over 20,000 characters is refused. [`with_persona`](../../surfsense_local/backend/modules/persona/apply.py) appends it to the instruction of a Basic (Q&A) chat turn, of Today and of the agent, after a line saying it sets tone only. The agent's instructions come from `agent_prompt()`, which both engines read: each turn rewrites opencode's configuration from it, so an edit reaches opencode and Claude Code on the next turn ([agent](agent.md#the-configuration)). The edit box is Settings › Persona.

The agent can have its own, a second file `agent-persona.md` read by `GET /persona/agent` and replaced by `PUT /persona/agent`, with the same rules. `agent_prompt()` appends it in place of `persona.md` when it exists, and falls back to `persona.md` when it does not, so nothing changes until one is saved. It is a separate file because the agent's prompt is about 12,000 tokens before the persona, and a small local model dropped a long persona on source-reading replies; a short one is followed better there ([agent](agent.md#the-configuration)). Basic chat and Today never read it. Its box is under the persona's, in Settings › Persona.

## Known gaps

- Today cannot add, move or finish a task.
- Only tasks are read. Canvas announcements and pages are not.
- The answer arrives whole, with no streaming: a constrained JSON reply does not read as prose while it arrives.
- The model cannot look at a result and then decide: "find then open" is one step, resolved by the server, and a name that matches more than one thing is asked about in the reply, not chosen.
- A model that ignores the schema can still be answered in plain text, but its actions are lost. The constrained reply has been run once against Qwen3-8B (Q4, through Ollama): it switched workspaces, opened and selected sources, but only after the instruction said outright that the model is not shown the sources and must not refuse. Other models are untested.
- Opening Today unmounts the workspace, so an unsent message in its composer is lost. Its ticks and open chat are kept in the browser's storage; whether a reply still being written survives the unmount has not been checked.
