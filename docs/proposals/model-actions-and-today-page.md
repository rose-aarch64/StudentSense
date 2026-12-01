---
status: in-progress
code:
  - surfsense_local/backend/modules/agent/tool_endpoint
  - surfsense_local/backend/modules/source_scope
  - surfsense_local/backend/modules/chat/runs
  - surfsense_local/frontend/src/features/chat
  - surfsense_local/frontend/src/features/sources
  - surfsense_local/frontend/src/features/dashboard
---

# Model actions in workspace chats

> The agent in a workspace chat can select sources and open a document in the app. Phase 2 moves Today to a page where the model can do the same and switch workspace.

Someone who says "open my lab report notes" or "use only chapter 4" has to find the source, tick it and open it by hand. The agent already has tools, but none changes what the person sees, and it can only use the sources already ticked.

## What changes

| | Now | With this |
|---|---|---|
| "Open the lab notes" | find and click the source | the agent opens its preview |
| "Use only my chapter 4 notes" | tick each source | the agent sets the ticks |
| A source that is not ticked | the agent cannot see it | the agent can find it by name, then tick it |

## Decisions

- **Three tools, named for what a click does.** `find_sources(query)` searches the whole workspace by title and returns ids with names, ticked or not. `select_sources(ids | all | none)` sets the thread's ticks. `open_document(id)` opens the preview. Rejected: one `ui_action` tool taking a verb, because small local models call narrow tools more reliably.
- **Selection is stored and shown, both.** The ticks live in the page (remembered per workspace in the browser) and each send stores them as the thread's scope, so the page is the source of truth. `select_sources` therefore writes the thread's scope with `store_thread_scope`, so the next tool in the same turn sees the new ticks, and sends a `ui-action` frame that sets the page's ticks to match. Without the frame, the person's next message would send the old ticks and undo it. Rejected: storing alone, for that reason.
- **Opening is a frame.** `open_document` checks the id belongs to the workspace, then sends a `ui-action` frame. The page replays frames like any other, so a window that attaches late still opens the preview. The frame carries its number and the page acts on a number once, so a reattach does not fire it twice.
- **Frames are sent from the endpoint's async side.** A tool returns its actions in its result, and `offered_tools.call`, which runs on the event loop, adds them to the thread's run after the tool's transaction commits. No tool touches `Run` from a worker thread. A refused tool sends none.
- **The tools run in the tool endpoint**, listed beside `search_sources` and given to both engines the same way. A call from an address that names no agent thread is refused, as the others are.
- **Agent threads only.** Basic (Q&A) chats have no tools and stay as they are.

## Open

- **Whether the page can act on a `ui-action` frame** without rendering the thread again per frame. The chat's render budget is tested ([`dashboard-streaming.test.tsx`](../../surfsense_local/frontend/src/features/dashboard/dashboard-streaming.test.tsx)), so the handler goes where frame listeners already are.

## Phase 2: Today

Same feature, built after the frame mechanism is proven in workspace chats. Approved with the mockup of Today as a page: the day's tasks, then a chat where "Open my lab report notes" switches to Biology 101 and opens Lab notes.pdf, with a line saying what it did.

- **Today is a page, not a dialog.** The app has no router, so it is a view the dashboard shows in place of the workspace, with the rail beside it and a Back button. Its conversation lives above the workspace, so leaving and returning keeps it, and a restart forgets it.
- **Today can switch workspace, select sources and open a source**, by the constrained reply below. Workspace chats do not get `switch_workspace`: their turn belongs to one workspace's thread.
- **A switch writes first, then moves.** The ticks and the preview are already saved per workspace in the browser, and a workspace reads them as it mounts, so the page saves what each action asks and then selects the last action's workspace. Nothing waits on a mount.
- **Today's reply does not stream, and sends no `ui-action` frames.** The server returns the resolved actions beside the text, and a constrained JSON reply does not read as prose while it arrives.
- **How Today's model acts was open.** Its call has no tool support, because `Message` and `Delta` carry text only. The spike found:
  - **A. Run Today on the agent engine.** `chat_threads.workspace_id` is not null and 49 references in 16 files under `modules/agent` and `modules/chat` read it, as do the per-workspace thread folder and the tool endpoint's address. Today would need a nullable column, a migration and each of those paths checked. Rejected unless C fails.
  - **B. Add tool calls to the plain call.** Four generators (`openai_compatible`, `llamacpp`, `openai_responses`, the Claude subscription) each need tool-call parsing, plus a loop, and a small local model has to call tools reliably. Rejected: more work than C for the same reach.
  - **C. One constrained reply.** Every generator's `chat` already takes `json_schema`. Today asks for `{"text": ..., "actions": [...]}`, where an action names a workspace or a source by its words, not an id: `{"action": "open_document", "workspace": "Biology 101", "title": "Lab notes"}`. The server resolves the names with the same title match `find_sources` uses and the same usability rule, and sends the `ui-action` frames itself. An ambiguous or missing match becomes a line in the reply saying what it found, and no action. No tool loop, so no second model call and no ids to hand the model.
  - Recommendation: C. Its weak spots: llama.cpp can answer a `json_schema` request unconstrained after a 400 ([`provider.py`](../../surfsense_local/backend/modules/llm/providers/llamacpp/provider.py)), so a reply that does not parse is shown as plain text with no action; and the model cannot look at a result and then decide, so "find then open" is one step, resolved by the server.
