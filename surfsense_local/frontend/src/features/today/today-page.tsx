import { useEffect, useState, type ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { ArrowLeftIcon } from "@/components/ui/icons"
import { CitationChunkText } from "@/features/chat/citation-chunk-text"
import { intl } from "@/i18n/intl"

import { fetchDay } from "./api"

/**
 * Outside every workspace: the day's tasks above the chat, which is the
 * workspace chat window pointed at Today's own hidden workspace.
 */
export function TodayPage({
  onBack,
  children,
}: {
  onBack: () => void
  children: ReactNode
}) {
  const [day, setDay] = useState<string | null>(null)

  // Read each time the page opens: tasks change while it is away.
  useEffect(() => {
    const controller = new AbortController()
    fetchDay(controller.signal)
      .then((reply) => setDay(reply.text))
      // The chat still works without it.
      .catch(() => undefined)
    return () => controller.abort()
  }, [])

  return (
    <section
      aria-label={intl.formatMessage({
        id: "today_dialog_title",
        defaultMessage: "Today",
      })}
      className="flex h-full min-h-0 flex-1 flex-col overflow-hidden"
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
      {day ? (
        <div className="mx-5 mb-3 max-h-48 shrink-0 overflow-y-auto rounded-lg bg-muted px-3 py-2 text-sm select-text">
          <CitationChunkText content={day} />
        </div>
      ) : null}
      <div className="min-h-0 flex-1">{children}</div>
    </section>
  )
}
