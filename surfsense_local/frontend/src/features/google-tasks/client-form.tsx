import { useId, useState, type FormEvent } from "react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { intl } from "@/i18n/intl"

import { googleErrorText } from "./error-text"
import { useSaveClient } from "./use-google-tasks"

/** The user's own Google OAuth client: what lets SurfSense ask Google for a sign-in. */
export function ClientForm({ redirectUri }: { redirectUri: string }) {
  const idId = useId()
  const secretId = useId()
  const [clientId, setClientId] = useState("")
  const [secret, setSecret] = useState("")
  const save = useSaveClient()
  const incomplete = clientId.trim() === "" || secret.trim() === ""

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (incomplete) return
    save.mutate(
      { client_id: clientId.trim(), client_secret: secret.trim() },
      // Gone from the form the moment it has been saved.
      { onSuccess: () => setSecret("") }
    )
  }

  return (
    <form onSubmit={submit}>
      <FieldGroup>
        <p className="text-sm text-muted-foreground">
          {intl.formatMessage({
            id: "google_tasks_client_steps_body",
            defaultMessage:
              "In Google Cloud, create an OAuth client of type Desktop app, turn on the Google Tasks API, and add the scope https://www.googleapis.com/auth/tasks to the consent screen. An app left in Testing signs you out every 7 days, so publish it. Both values are stored encrypted on this computer.",
          })}
        </p>
        <p className="text-sm text-muted-foreground">
          {intl.formatMessage(
            {
              id: "google_tasks_client_redirect_body",
              defaultMessage:
                "After you sign in, Google sends your browser back to <code>{address}</code>. Nothing needs registering for it.",
            },
            {
              address: redirectUri,
              code: (chunks) => (
                <code className="font-mono text-foreground">{chunks}</code>
              ),
            }
          )}
        </p>
        <Field>
          <FieldLabel htmlFor={idId}>
            {intl.formatMessage({
              id: "google_tasks_client_id_label",
              defaultMessage: "OAuth client ID",
            })}
          </FieldLabel>
          <Input
            id={idId}
            value={clientId}
            onChange={(event) => setClientId(event.target.value)}
            autoComplete="off"
          />
        </Field>
        <Field>
          <FieldLabel htmlFor={secretId}>
            {intl.formatMessage({
              id: "google_tasks_client_secret_label",
              defaultMessage: "OAuth client secret",
            })}
          </FieldLabel>
          <Input
            id={secretId}
            type="password"
            value={secret}
            onChange={(event) => setSecret(event.target.value)}
            autoComplete="off"
          />
          <FieldDescription>
            {intl.formatMessage({
              id: "google_tasks_client_secret_body",
              defaultMessage:
                "Google calls this the client secret, though for this kind of client it is not truly secret.",
            })}
          </FieldDescription>
        </Field>
        {save.error ? (
          <Alert variant="destructive">
            <AlertDescription>{googleErrorText(save.error)}</AlertDescription>
          </Alert>
        ) : null}
        <div>
          <Button type="submit" disabled={incomplete || save.isPending}>
            {save.isPending ? <Spinner data-icon="inline-start" /> : null}
            {intl.formatMessage({
              id: "google_tasks_client_save_button",
              defaultMessage: "Save client",
            })}
          </Button>
        </div>
      </FieldGroup>
    </form>
  )
}
