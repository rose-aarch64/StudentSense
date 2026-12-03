import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"

import { render } from "@/test-utils"

import { GoogleTasksSettings } from "./google-tasks-settings"

const REDIRECT = "http://127.0.0.1:4929/google-tasks/callback"
const AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth?state=abc"

type World = {
  clientId: string | null
  signedIn: boolean
  autoPush: boolean
  pushedAt: string | null
  pushError: string | null
  syncResult: { pushed: number; deleted: number; error: string | null }
}

function status(world: World) {
  return {
    connected: world.clientId !== null,
    client_id: world.clientId,
    signed_in: world.signedIn,
    auto_push: world.autoPush,
    pushed_at: world.pushedAt,
    push_error: world.pushError,
    redirect_uri: REDIRECT,
  }
}

/** The backend's /google-tasks routes, in memory; every request is recorded. */
function stubGoogleTasks(world: World) {
  async function handle(input: RequestInfo | URL, init?: RequestInit) {
    const path = String(input)
    const method = (init?.method ?? "GET").toUpperCase()
    if (path === "/google-tasks/connection" && method === "GET") {
      return Response.json(status(world))
    }
    if (path === "/google-tasks/client" && method === "PUT") {
      world.clientId = JSON.parse(String(init?.body)).client_id
      return Response.json(status(world))
    }
    if (path === "/google-tasks/sign-in" && method === "POST") {
      return Response.json({ authorization_url: AUTH_URL })
    }
    if (path === "/google-tasks/sync" && method === "POST") {
      return Response.json(world.syncResult)
    }
    if (path === "/google-tasks/connection" && method === "PATCH") {
      world.autoPush = JSON.parse(String(init?.body)).auto_push
      return Response.json(status(world))
    }
    if (path === "/google-tasks/connection" && method === "DELETE") {
      world.clientId = null
      world.signedIn = false
      return new Response(null, { status: 204 })
    }
    return Response.json([])
  }
  const fetches = vi.fn(handle)
  vi.stubGlobal("fetch", fetches)
  return fetches
}

function world(overrides: Partial<World> = {}): World {
  return {
    clientId: null,
    signedIn: false,
    autoPush: false,
    pushedAt: null,
    pushError: null,
    syncResult: { pushed: 2, deleted: 1, error: null },
    ...overrides,
  }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  delete (window as { surfsense?: unknown }).surfsense
})

describe("Google Tasks settings", () => {
  it("shows the redirect address and the setup steps before a client is saved", async () => {
    stubGoogleTasks(world())

    render(<GoogleTasksSettings />)

    expect(await screen.findByLabelText("OAuth client ID")).toBeTruthy()
    expect(screen.getByLabelText("OAuth client secret")).toBeTruthy()
    expect(screen.getByText(/Desktop app/)).toBeTruthy()
    expect(screen.getByText(new RegExp(REDIRECT))).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Sync now" })).toBeNull()
  })

  it("says what comes back from Google and what does not", async () => {
    stubGoogleTasks(world())

    render(<GoogleTasksSettings />)

    expect(
      await screen.findByText(
        /Tasks you add or tick off in Google Tasks come back here too/
      )
    ).toBeTruthy()
    expect(
      screen.getByText(
        /Other changes you make in Google Tasks are not copied back/
      )
    ).toBeTruthy()
  })

  it("saves the client and clears the secret from the form", async () => {
    const fetches = stubGoogleTasks(world())
    const user = userEvent.setup()
    render(<GoogleTasksSettings />)

    await user.type(await screen.findByLabelText("OAuth client ID"), "cid")
    await user.type(screen.getByLabelText("OAuth client secret"), "shh")
    await user.click(screen.getByRole("button", { name: "Save client" }))

    expect(
      await screen.findByRole("button", { name: "Sign in to Google" })
    ).toBeTruthy()
    const put = fetches.mock.calls.find(([, init]) => init?.method === "PUT")
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({
      client_id: "cid",
      client_secret: "shh",
    })
    expect(screen.queryByDisplayValue("shh")).toBeNull()
  })

  it("opens Google's page in the browser when signing in", async () => {
    stubGoogleTasks(world({ clientId: "cid" }))
    const openExternal = vi.fn().mockResolvedValue(undefined)
    ;(window as { surfsense?: unknown }).surfsense = { openExternal }
    const user = userEvent.setup()
    render(<GoogleTasksSettings />)

    await user.click(
      await screen.findByRole("button", { name: "Sign in to Google" })
    )

    await waitFor(() => expect(openExternal).toHaveBeenCalledWith(AUTH_URL))
    expect(
      screen.getByText("Waiting for you to finish signing in, in your browser.")
    ).toBeTruthy()
  })

  it("shows when the last copy worked", async () => {
    stubGoogleTasks(
      world({
        clientId: "cid",
        signedIn: true,
        autoPush: true,
        pushedAt: "2026-12-03T15:30:00Z",
      })
    )

    render(<GoogleTasksSettings />)

    expect(await screen.findByText(/Last copied/)).toBeTruthy()
  })

  it("says why the last copy failed, in words", async () => {
    stubGoogleTasks(
      world({
        clientId: "cid",
        signedIn: true,
        autoPush: true,
        pushError: "google_token_refused",
      })
    )

    render(<GoogleTasksSettings />)

    expect(await screen.findByText(/signs you out every 7 days/)).toBeTruthy()
  })

  it("says the Tasks API is off in Google Cloud, not that the sign-in failed", async () => {
    stubGoogleTasks(
      world({
        clientId: "cid",
        signedIn: true,
        autoPush: true,
        pushError: "google_api_disabled",
      })
    )

    render(<GoogleTasksSettings />)

    expect(
      await screen.findByText(/Google Tasks API is not turned on/)
    ).toBeTruthy()
    expect(screen.queryByText(/signs you out every 7 days/)).toBeNull()
  })

  it("Sync now copies, says how many, and reloads the status", async () => {
    const fetches = stubGoogleTasks(world({ clientId: "cid", signedIn: true }))
    const user = userEvent.setup()
    render(<GoogleTasksSettings />)

    await user.click(await screen.findByRole("button", { name: "Sync now" }))

    expect(await screen.findByText("Copied 2, removed 1.")).toBeTruthy()
    const posts = fetches.mock.calls.filter(
      ([path, init]) => path === "/google-tasks/sync" && init?.method === "POST"
    )
    expect(posts).toHaveLength(1)
  })

  it("turns the timed copy on and off with the switch", async () => {
    const fetches = stubGoogleTasks(world({ clientId: "cid", signedIn: true }))
    const user = userEvent.setup()
    render(<GoogleTasksSettings />)

    await user.click(await screen.findByRole("switch"))

    await waitFor(() => {
      const patch = fetches.mock.calls.find(
        ([, init]) => init?.method === "PATCH"
      )
      expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ auto_push: true })
    })
  })

  it("disconnects, warns that the Google list stays, and returns to the form", async () => {
    stubGoogleTasks(world({ clientId: "cid", signedIn: true }))
    const user = userEvent.setup()
    render(<GoogleTasksSettings />)

    expect(
      await screen.findByText(/Delete it there before connecting again/)
    ).toBeTruthy()
    await user.click(screen.getByRole("button", { name: "Disconnect" }))

    expect(await screen.findByLabelText("OAuth client ID")).toBeTruthy()
  })
})
