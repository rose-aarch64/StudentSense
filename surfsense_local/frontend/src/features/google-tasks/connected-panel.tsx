import { useEffect, useState } from "react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Spinner } from "@/components/ui/spinner"
import { Switch } from "@/components/ui/switch"
import { intl } from "@/i18n/intl"

import type { ConnectionStatus } from "./api"
import { googleCodeText, googleErrorText } from "./error-text"
import {
  useDisconnect,
  useGoogleConnection,
  useSetAutoPush,
  useSignIn,
  useSyncNow,
} from "./use-google-tasks"

// Google's page is open in the browser: reload the status until it comes back.
const POLL_MS = 2000
// The API forgets a started sign-in after ten minutes.
const GIVE_UP_MS = 10 * 60 * 1000

/** A saved client: sign in to Google, then copy now or keep the copy current. */
export function ConnectedPanel({ status }: { status: ConnectionStatus }) {
  // Lives here, not above, so disconnecting unmounts the panel and forgets it.
  const [started, setStarted] = useState(false)
  const waiting = started && !status.signed_in
  useGoogleConnection(waiting ? POLL_MS : false)
  useEffect(() => {
    if (!started) return
    const timer = setTimeout(() => setStarted(false), GIVE_UP_MS)
    return () => clearTimeout(timer)
  }, [started])
  const signIn = useSignIn(() => setStarted(true))
  const sync = useSyncNow()
  const disconnect = useDisconnect()
  const autoPush = useSetAutoPush()
  const busy = sync.isPending || disconnect.isPending
  const error = signIn.error ?? sync.error ?? disconnect.error ?? autoPush.error

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm">
        {status.signed_in
          ? intl.formatMessage({
              id: "google_tasks_signed_in_status",
              defaultMessage:
                "Signed in. Your to-dos are copied to the list SurfSense in Google Tasks.",
            })
          : intl.formatMessage({
              id: "google_tasks_signed_out_status",
              defaultMessage:
                "Client saved. Sign in to start copying your to-dos.",
            })}
      </p>

      <div className="flex flex-wrap gap-2">
        {status.signed_in ? (
          <Button type="button" disabled={busy} onClick={() => sync.mutate()}>
            {sync.isPending ? <Spinner data-icon="inline-start" /> : null}
            {intl.formatMessage({
              id: "google_tasks_sync_button",
              defaultMessage: "Sync now",
            })}
          </Button>
        ) : (
          <Button
            type="button"
            disabled={busy || signIn.isPending}
            onClick={() => signIn.mutate()}
          >
            {signIn.isPending ? <Spinner data-icon="inline-start" /> : null}
            {intl.formatMessage({
              id: "google_tasks_sign_in_button",
              defaultMessage: "Sign in to Google",
            })}
          </Button>
        )}
        <Button
          type="button"
          variant="ghost"
          disabled={busy}
          onClick={() => disconnect.mutate()}
        >
          {intl.formatMessage({
            id: "google_tasks_disconnect_button",
            defaultMessage: "Disconnect",
          })}
        </Button>
      </div>

      {waiting ? (
        <p className="text-sm text-muted-foreground">
          {intl.formatMessage({
            id: "google_tasks_sign_in_waiting_status",
            defaultMessage:
              "Waiting for you to finish signing in, in your browser.",
          })}
        </p>
      ) : null}

      {status.signed_in ? (
        <div className="flex items-start gap-3">
          <Switch
            aria-labelledby="google-tasks-auto-push-label"
            checked={status.auto_push}
            disabled={busy || autoPush.isPending}
            onCheckedChange={(checked) => autoPush.mutate(checked)}
          />
          <div className="flex flex-col gap-1 text-sm">
            <p id="google-tasks-auto-push-label" className="font-medium">
              {intl.formatMessage({
                id: "google_tasks_auto_push_label",
                defaultMessage: "Keep Google Tasks up to date",
              })}
            </p>
            <p className="text-muted-foreground">
              {intl.formatMessage({
                id: "google_tasks_auto_push_body",
                defaultMessage:
                  "Copies your to-do list to Google every 15 minutes while SurfSense is running.",
              })}
            </p>
            <PushLine status={status} />
          </div>
        </div>
      ) : null}

      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{googleErrorText(error)}</AlertDescription>
        </Alert>
      ) : null}
      {sync.data && !sync.data.error ? (
        <p className="text-sm text-muted-foreground">
          {intl.formatMessage(
            {
              id: "google_tasks_sync_result_status",
              defaultMessage: "Copied {pushed, number}, removed {deleted, number}.",
            },
            { pushed: sync.data.pushed, deleted: sync.data.deleted }
          )}
        </p>
      ) : null}

      <p className="text-sm text-muted-foreground">
        {intl.formatMessage({
          id: "google_tasks_disconnect_note_body",
          defaultMessage:
            "Disconnecting leaves the SurfSense list in Google. Delete it there before connecting again, or its tasks will appear twice.",
        })}
      </p>
    </div>
  )
}

/** How the last copy went: why it failed, when it worked, or that it has not run. */
function PushLine({ status }: { status: ConnectionStatus }) {
  const text = status.push_error
    ? googleCodeText(status.push_error)
    : status.pushed_at
      ? intl.formatMessage(
          {
            id: "google_tasks_pushed_status",
            defaultMessage: "Last copied {when, date, ::yMMMdjm}",
          },
          { when: new Date(status.pushed_at) }
        )
      : intl.formatMessage({
          id: "google_tasks_not_pushed_status",
          defaultMessage: "Not copied yet.",
        })
  return <p className="text-muted-foreground">{text}</p>
}
