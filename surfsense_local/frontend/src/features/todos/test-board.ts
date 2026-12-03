import { vi } from "vitest"

import type { Board, Todo } from "./api"

export function task(overrides: Partial<Todo> = {}): Todo {
  return {
    id: 1,
    workspace_id: null,
    title: "Read ch. 4",
    subject: null,
    priority: "medium",
    description: null,
    due_at: null,
    done_at: null,
    done: false,
    source: "manual",
    source_key: null,
    created_at: "2026-11-24T00:00:00Z",
    updated_at: "2026-11-24T00:00:00Z",
    ...overrides,
  }
}

const WEEK = 7 * 86_400_000

/** A rough stand-in for the backend's sections: enough to render, not to bucket. */
export function boardOf(tasks: Todo[]): Board {
  const now = Date.now()
  const open = tasks.filter((t) => !t.done)
  const due = (t: Todo) => (t.due_at ? new Date(t.due_at).getTime() : null)
  const late = (t: Todo) => (due(t) ?? now) < now
  return {
    today: "2026-11-24",
    overdue: open.filter((t) => late(t) && now - (due(t) ?? now) <= WEEK),
    this_week: [
      {
        date: "2026-11-24",
        today: true,
        todos: open.filter((t) => due(t) !== null && !late(t)),
      },
    ],
    next_week: [],
    in_two_weeks: [],
    future: [],
    undated: open.filter((t) => t.due_at === null),
    done: tasks.filter((t) => t.done),
    older: open.filter((t) => late(t) && now - (due(t) ?? now) > WEEK),
  }
}

/** The backend's /todos routes, kept in memory; every request is recorded. */
export function stubTodos(initial: Todo[]) {
  let tasks = [...initial]
  let nextId = 100
  async function handle(input: RequestInfo | URL, init?: RequestInit) {
    const path = String(input)
    const method = (init?.method ?? "GET").toUpperCase()
    if (path === "/todos/board") return Response.json(boardOf(tasks))
    if (path === "/todos" && method === "GET") return Response.json(tasks)
    if (path === "/todos" && method === "POST") {
      const body = JSON.parse(String(init?.body))
      const created = task({
        id: nextId++,
        title: body.title,
        due_at: body.due_at ?? null,
        subject: body.subject ?? null,
        priority: body.priority ?? "medium",
        description: body.description ?? null,
      })
      tasks = [...tasks, created]
      return Response.json(created, { status: 201 })
    }
    const one = path.match(/^\/todos\/(\d+)$/)
    if (one && method === "PATCH") {
      const body = JSON.parse(String(init?.body))
      tasks = tasks.map((t) =>
        t.id === Number(one[1])
          ? {
              ...t,
              ...body,
              ...("done" in body && {
                done: body.done,
                done_at: body.done ? "2026-11-24T12:00:00Z" : null,
              }),
            }
          : t
      )
      return Response.json(tasks.find((t) => t.id === Number(one[1])))
    }
    if (one && method === "DELETE") {
      tasks = tasks.filter((t) => t.id !== Number(one[1]))
      return new Response(null, { status: 204 })
    }
    return Response.json([])
  }
  const fetches = vi.fn(handle)
  vi.stubGlobal("fetch", fetches)
  return fetches
}

/** The bodies of every request this test made with `method`, in order. */
export function sentBodies(
  fetches: ReturnType<typeof stubTodos>,
  method: string
) {
  return fetches.mock.calls
    .filter(([, init]) => init?.method === method)
    .map(([, init]) => JSON.parse(String(init?.body)))
}

/** The body of the one request this test made with `method`. */
export function sentBody(
  fetches: ReturnType<typeof stubTodos>,
  method: string
) {
  return sentBodies(fetches, method)[0]
}
