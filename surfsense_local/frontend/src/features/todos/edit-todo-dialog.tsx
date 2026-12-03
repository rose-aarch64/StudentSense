import { useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { intl } from "@/i18n/intl"

import type { Todo } from "./api"
import { TodoFields, type TodoFieldValues } from "./todo-fields"
import { useChangeTodo } from "./use-todos"

/** The day a due time falls on, on the user's clock, as a date box reads it. */
function dayOf(dueAt: string | null): string {
  if (!dueAt) return ""
  const due = new Date(dueAt)
  const month = String(due.getMonth() + 1).padStart(2, "0")
  const date = String(due.getDate()).padStart(2, "0")
  return `${due.getFullYear()}-${month}-${date}`
}

/** Change a task's title, due day, subject, priority and description. */
export function EditTodoDialog({
  todo,
  onOpenChange,
}: {
  todo: Todo
  onOpenChange: (open: boolean) => void
}) {
  const change = useChangeTodo()
  const [title, setTitle] = useState(todo.title)
  const startDay = dayOf(todo.due_at)
  const [day, setDay] = useState(startDay)
  const [fields, setFields] = useState<TodoFieldValues>({
    subject: todo.subject ?? "",
    priority: todo.priority,
    description: todo.description ?? "",
  })
  const blank = title.trim() === ""

  const save = (event: FormEvent) => {
    event.preventDefault()
    if (blank) return
    change.mutate(
      {
        id: todo.id,
        change: {
          title: title.trim(),
          // An untouched day keeps its exact time; a new one is due by its end.
          due_at:
            day === startDay
              ? todo.due_at
              : day
                ? new Date(`${day}T23:59:00`).toISOString()
                : null,
          subject: fields.subject.trim() || null,
          priority: fields.priority,
          description: fields.description.trim() || null,
        },
      },
      { onSuccess: () => onOpenChange(false) }
    )
  }

  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>
            {intl.formatMessage({
              id: "todos_edit_title",
              defaultMessage: "Edit task",
            })}
          </DialogTitle>
        </DialogHeader>
        <form className="flex flex-col gap-3" onSubmit={save}>
          <div className="flex gap-2">
            <Input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              aria-label={intl.formatMessage({
                id: "todos_edit_title_aria",
                defaultMessage: "Title",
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
          </div>
          <TodoFields values={fields} onChange={setFields} multiline />
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
            >
              {intl.formatMessage({
                id: "todos_edit_cancel",
                defaultMessage: "Cancel",
              })}
            </Button>
            <Button type="submit" disabled={blank || change.isPending}>
              {intl.formatMessage({
                id: "todos_edit_save",
                defaultMessage: "Save",
              })}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
