import { useId } from "react"

import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { intl } from "@/i18n/intl"

import type { TodoPriority } from "./api"
import { useSubjects } from "./use-todos"

export type TodoFieldValues = {
  subject: string
  priority: TodoPriority
  description: string
}

export const NO_FIELDS: TodoFieldValues = {
  subject: "",
  priority: "medium",
  description: "",
}

const PRIORITIES: TodoPriority[] = ["low", "medium", "high"]

/** A subject, a priority and a description: the boxes the add form and the edit dialog share. */
export function TodoFields({
  values,
  onChange,
  multiline = false,
}: {
  values: TodoFieldValues
  onChange: (values: TodoFieldValues) => void
  multiline?: boolean
}) {
  const subjects = useSubjects()
  const listId = useId()
  const descriptionLabel = intl.formatMessage({
    id: "todos_description_aria",
    defaultMessage: "Description",
  })
  const descriptionHint = intl.formatMessage({
    id: "todos_description_placeholder",
    defaultMessage: "Description (optional)",
  })
  const Description = multiline ? Textarea : Input

  return (
    <div className="flex flex-wrap gap-2">
      <Input
        className="min-w-0 flex-1 basis-40"
        list={listId}
        value={values.subject}
        onChange={(event) =>
          onChange({ ...values, subject: event.target.value })
        }
        placeholder={intl.formatMessage({
          id: "todos_subject_placeholder",
          defaultMessage: "Subject (optional)",
        })}
        aria-label={intl.formatMessage({
          id: "todos_subject_aria",
          defaultMessage: "Subject",
        })}
      />
      <datalist id={listId}>
        {subjects.map((subject) => (
          <option key={subject} value={subject} />
        ))}
      </datalist>
      <select
        className="h-8 shrink-0 rounded-lg border border-input bg-transparent px-2 text-base md:text-sm dark:bg-input/30"
        value={values.priority}
        onChange={(event) =>
          onChange({
            ...values,
            priority: event.target.value as TodoPriority,
          })
        }
        aria-label={intl.formatMessage({
          id: "todos_priority_aria",
          defaultMessage: "Priority",
        })}
      >
        {PRIORITIES.map((priority) => (
          <option key={priority} value={priority}>
            {priorityLabel(priority)}
          </option>
        ))}
      </select>
      <Description
        className="basis-full"
        value={values.description}
        onChange={(event) =>
          onChange({ ...values, description: event.target.value })
        }
        placeholder={descriptionHint}
        aria-label={descriptionLabel}
      />
    </div>
  )
}

function priorityLabel(priority: TodoPriority): string {
  switch (priority) {
    case "low":
      return intl.formatMessage({
        id: "todos_priority_low",
        defaultMessage: "Low",
      })
    case "medium":
      return intl.formatMessage({
        id: "todos_priority_medium",
        defaultMessage: "Medium",
      })
    case "high":
      return intl.formatMessage({
        id: "todos_priority_high",
        defaultMessage: "High",
      })
  }
}
