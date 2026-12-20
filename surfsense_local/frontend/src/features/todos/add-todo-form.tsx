import { useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { intl } from "@/i18n/intl"

import { DueFields, END_OF_DAY, dueAt } from "./due-fields"
import { NO_FIELDS, TodoFields, type TodoFieldValues } from "./todo-fields"
import { useAddTodo } from "./use-todos"

/** A line to add a task, with its subject, priority and description under it; Enter adds it too. */
export function AddTodoForm() {
  const [title, setTitle] = useState("")
  const [day, setDay] = useState("")
  const [time, setTime] = useState(END_OF_DAY)
  const [fields, setFields] = useState<TodoFieldValues>(NO_FIELDS)
  const add = useAddTodo()
  const blank = title.trim() === ""

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (blank) return
    add.mutate(
      {
        title: title.trim(),
        ...(day && { due_at: dueAt(day, time) ?? undefined }),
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
          setTime(END_OF_DAY)
          setFields(NO_FIELDS)
        },
      }
    )
  }

  return (
    <form className="flex shrink-0 flex-col gap-2" onSubmit={submit}>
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
      <DueFields day={day} time={time} onDay={setDay} onTime={setTime} />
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
