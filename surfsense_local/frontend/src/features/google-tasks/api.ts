import { request, requestJson } from "@/lib/api"

// The backend's /google-tasks routes, as `modules/google_tasks/schemas.py` returns them.

export type ConnectionStatus = {
  connected: boolean
  client_id: string | null
  signed_in: boolean
  // The timed copy: its switch, when it last worked, and the code of how its
  // last pass failed.
  auto_push: boolean
  pushed_at: string | null
  push_error: string | null
  // Where Google sends the browser back after sign-in.
  redirect_uri: string
}

export type ClientInput = { client_id: string; client_secret: string }

export type PushResult = { pushed: number; deleted: number; error: string | null }

export function readConnection(
  signal?: AbortSignal
): Promise<ConnectionStatus> {
  return requestJson<ConnectionStatus>("/google-tasks/connection", { signal })
}

export function saveClient(input: ClientInput): Promise<ConnectionStatus> {
  return requestJson<ConnectionStatus>("/google-tasks/client", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  })
}

/** The address of Google's sign-in page, to open in the browser. */
export async function startSignIn(): Promise<string> {
  const started = await requestJson<{ authorization_url: string }>(
    "/google-tasks/sign-in",
    { method: "POST" }
  )
  return started.authorization_url
}

export function syncNow(): Promise<PushResult> {
  return requestJson<PushResult>("/google-tasks/sync", { method: "POST" })
}

export function setAutoPush(enabled: boolean): Promise<ConnectionStatus> {
  return requestJson<ConnectionStatus>("/google-tasks/connection", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ auto_push: enabled }),
  })
}

export async function disconnectGoogle(): Promise<void> {
  await request("/google-tasks/connection", { method: "DELETE" })
}
