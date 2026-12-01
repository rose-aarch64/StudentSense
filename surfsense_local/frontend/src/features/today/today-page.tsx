import { useEffect, useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import { ArrowLeftIcon } from "@/components/ui/icons"
import { Input } from "@/components/ui/input"
import { CitationChunkText } from "@/features/chat/citation-chunk-text"
import { useAppHeight } from "@/features/dashboard/use-app-height"
import { useCompactLayout } from "@/features/dashboard/use-compact-layout"
import { intl } from "@/i18n/intl"
import { cn } from "@/lib/utils"

import { fetchDay, type TodayAction } from "./api"
import type { TodayConversation } from "./use-today"

/** One muted line saying what a reply did on screen. */
function actionLine(action: TodayAction): string {
  const workspace = action.workspace_name
  if (action.action === "open_document") {
    return intl.formatMessage(
      {
        id: "today_action_opened_status",
        defaultMessage: "Opened {title} in {workspace}",
      },
      { title: action.title ?? "", workspace }
    )
  }
  if (action.action === "select_sources") {
    return action.all
      ? intl.formatMessage(
          {
            id: "today_action_selected_all_status",
            defaultMessage: "Selected every source in {workspace}",
          },
          { workspace }
        )
      : intl.formatMessage(
          {
            id: "today_action_selected_status",
            defaultMessage:
              "Selected {count, plural, one {# source} other {# sources}} in {workspace}",
          },
          { count: action.document_ids.length, workspace }
        )
  }
  return intl.formatMessage(
    {
      id: "today_action_switched_status",
      defaultMessage: "Switched to {workspace}",
    },
    { workspace }
  )
}

/**
 * Outside every workspace: the day's tasks, then a chat that reads them and can
 * take the person to a workspace, a source selection or a source's preview.
 */
export function TodayPage({
  today,
  onBack,
}: {
  today: TodayConversation
  onBack: () => void
}) {
  const { turns, pending, failure, ask } = today
  // The workspace sizes the page to the visible height on a phone; this view
  // replaces it, so the box stays above the keyboard here too.
  useAppHeight(useCompactLayout())
  const [draft, setDraft] = useState("")
  const [day, setDay] = useState<string | null>(null)
  const dayQuestion = intl.formatMessage({
    id: "today_quick_button",
    defaultMessage: "What’s going on today?",
  })

  // Read each time the page opens: tasks change while it is away.
  useEffect(() => {
    const controller = new AbortController()
    fetchDay(controller.signal)
      .then((reply) => setDay(reply.text))
      // The chat still works without it.
      .catch(() => undefined)
    return () => controller.abort()
  }, [])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    void ask(draft)
    setDraft("")
  }

  return (
    <section
      aria-label={intl.formatMessage({
        id: "today_dialog_title",
        defaultMessage: "Today",
      })}
      className="flex h-full min-h-0 flex-col overflow-hidden"
    >
      <header className="flex items-center gap-2 px-5 py-3">
        <Button type="button" variant="ghost" size="sm" onClick={onBack}>
          <ArrowLeftIcon />
          {intl.formatMessage({
            id: "today_back_button",
            defaultMessage: "Back",
          })}
        </Button>
        <h2 className="font-heading text-base font-medium">
          {intl.formatMessage({
            id: "today_dialog_title",
            defaultMessage: "Today",
          })}
        </h2>
      </header>
      <div className="mx-auto flex min-h-0 w-full max-w-2xl flex-1 flex-col gap-3 px-5 pb-5">
        <p className="text-sm text-pretty text-muted-foreground">
          {intl.formatMessage({
            id: "today_page_body",
            defaultMessage:
              "Ask about your day. It reads your to-dos across every workspace and suggests a plan. It can also open a workspace or a source for you. It does not change your to-dos.",
          })}
        </p>
        {day ? (
          <div className="max-h-48 shrink-0 overflow-y-auto rounded-lg bg-muted px-3 py-2 text-sm select-text">
            <CitationChunkText content={day} />
          </div>
        ) : null}
        <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto">
          {turns.length === 0 ? (
            <div>
              <Button
                type="button"
                variant="outline"
                disabled={pending}
                onClick={() => void ask(dayQuestion)}
              >
                {dayQuestion}
              </Button>
            </div>
          ) : (
            turns.map((turn, at) => (
              <div
                key={at}
                className={cn(
                  "flex max-w-[85%] flex-col gap-1",
                  turn.role === "user" ? "self-end" : "self-start"
                )}
              >
                <div
                  className={cn(
                    "rounded-lg px-3 py-2 text-sm select-text",
                    turn.role === "user"
                      ? "bg-primary text-primary-foreground"
                      : "bg-muted"
                  )}
                >
                  {turn.role === "user" ? (
                    turn.text
                  ) : (
                    <CitationChunkText content={turn.text} />
                  )}
                </div>
                {(turn.actions ?? []).map((action, index) => (
                  <p
                    key={index}
                    className="px-1 text-xs text-muted-foreground"
                  >
                    {actionLine(action)}
                  </p>
                ))}
              </div>
            ))
          )}
          {pending ? (
            <p className="text-sm text-muted-foreground" role="status">
              {intl.formatMessage({
                id: "today_thinking_status",
                defaultMessage: "Thinking…",
              })}
            </p>
          ) : null}
          {failure ? (
            <p className="text-sm text-destructive" role="alert">
              {failure === "no_model"
                ? intl.formatMessage({
                    id: "today_error_no_model",
                    defaultMessage: "Choose a chat model in Settings first.",
                  })
                : intl.formatMessage({
                    id: "today_error_failed",
                    defaultMessage: "The answer could not be fetched.",
                  })}
            </p>
          ) : null}
        </div>
        <form className="flex shrink-0 gap-2" onSubmit={submit}>
          <Input
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            aria-label={intl.formatMessage({
              id: "today_ask_placeholder",
              defaultMessage: "Ask about today",
            })}
            placeholder={intl.formatMessage({
              id: "today_ask_placeholder",
              defaultMessage: "Ask about today",
            })}
          />
          <Button type="submit" disabled={pending || draft.trim() === ""}>
            {intl.formatMessage({
              id: "today_ask_button",
              defaultMessage: "Ask",
            })}
          </Button>
        </form>
      </div>
    </section>
  )
}
