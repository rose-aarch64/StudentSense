import { useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { intl } from "@/i18n/intl"

import { NO_FIELDS, TodoFields, type TodoFieldValues } from "./todo-fields"
import { useAddTodo } from "./use-todos"

/** A line to add a task, with its subject, priority and description under it; Enter adds it too. */
export function AddTodoForm() {
  const [title, setTitle] = useState("")
  const [day, setDay] = useState("")
  const [fields, setFields] = useState<TodoFieldValues>(NO_FIELDS)
  const add = useAddTodo()
  const blank = title.trim() === ""

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (blank) return
    add.mutate(
      {
        title: title.trim(),
        // A day has no time: it is due by the end of it, on the user's clock.
        ...(day && { due_at: new Date(`${day}T23:59:00`).toISOString() }),
        // Left out when blank or default, so the server's defaults apply.
        ...(fields.subject.trim() && { subject: fields.subject.trim() }),
        ...(fields.priority !== "medium" && { priority: fields.priority }),
        ...(fields.description.trim() && {
          description: fields.description.trim(),
        }),
      },
      {
        onSuccess: () => {
          setTitle("")
          setDay("")
          setFields(NO_FIELDS)
        },
      }
    )
  }

  return (
    <form className="flex flex-col gap-2" onSubmit={submit}>
      <div className="flex gap-2">
      <Input
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        placeholder={intl.formatMessage({
          id: "todos_add_placeholder",
          defaultMessage: "Add a task",
        })}
        aria-label={intl.formatMessage({
          id: "todos_add_aria",
          defaultMessage: "New task",
        })}
      />
      <Input
        type="date"
        className="w-40 shrink-0"
        value={day}
        onChange={(event) => setDay(event.target.value)}
        aria-label={intl.formatMessage({
          id: "todos_add_due_aria",
          defaultMessage: "Due date",
        })}
      />
      <Button type="submit" disabled={blank || add.isPending}>
        {intl.formatMessage({
          id: "todos_add_button",
          defaultMessage: "Add",
        })}
      </Button>
      </div>
      <TodoFields values={fields} onChange={setFields} />
    </form>
  )
}
