import { describe, expect, it } from "vitest"

import { describeDestination } from "./api"

describe("the consent question for Google Tasks", () => {
  it("asks about using Google Tasks and says what is sent", () => {
    const copy = describeDestination(
      "host:accounts.google.com",
      "accounts.google.com",
      "google_tasks",
      ["oauth2.googleapis.com", "tasks.googleapis.com"]
    )

    expect(copy.title).toBe("Allow SurfSense to use your Google Tasks?")
    expect(copy.body).toContain("title, due date, notes")
    expect(copy.body).toContain("nothing else")
    expect(copy.details).toContain(
      "Allowing also lets SurfSense reach oauth2.googleapis.com and tasks.googleapis.com."
    )
  })
})
