import { useState } from "react"

import { useStableCallback } from "@/hooks/use-stable-callback"
import { ApiError } from "@/lib/api"

import { askToday, type TodayAction, type Turn } from "./api"

export type TodayFailure = "no_model" | "failed"

/**
 * The page's own conversation: kept here, sent whole with each question.
 * `onActions` hears what a reply asked the app to do, once it is shown.
 */
export function useToday(onActions: (actions: TodayAction[]) => void) {
  // A reply can land long after the render that asked: it calls what is current.
  const notify = useStableCallback(onActions)
  const [turns, setTurns] = useState<Turn[]>([])
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState<TodayFailure | null>(null)

  const ask = async (text: string) => {
    const question = text.trim()
    if (!question || pending) return
    setFailure(null)
    setPending(true)
    setTurns((all) => [...all, { role: "user", text: question }])
    try {
      const reply = await askToday(question, turns)
      setTurns((all) => [
        ...all,
        { role: "assistant", text: reply.text, actions: reply.actions },
      ])
      if (reply.actions.length > 0) notify(reply.actions)
    } catch (error) {
      // An unanswered question would sit before the next one in the history, and
      // some chat templates refuse two user turns in a row.
      setTurns((all) => all.slice(0, -1))
      setFailure(
        error instanceof ApiError && error.status === 409
          ? "no_model"
          : "failed"
      )
    } finally {
      setPending(false)
    }
  }

  return { turns, pending, failure, ask }
}

export type TodayConversation = ReturnType<typeof useToday>
