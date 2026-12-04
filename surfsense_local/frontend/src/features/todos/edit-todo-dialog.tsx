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
import { DueFields, dayOf, dueAt, timeOf } from "./due-fields"
import { TodoFields, type TodoFieldValues } from "./todo-fields"
import { useChangeTodo } from "./use-todos"

/** Change a task's title, due day and time, subject, priority and description. */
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
  const startTime = timeOf(todo.due_at)
  const [time, setTime] = useState(startTime)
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
          // An untouched day and time keep the exact moment, seconds included.
          due_at:
            day === startDay && time === startTime
              ? todo.due_at
              : dueAt(day, time),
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
            <DueFields day={day} time={time} onDay={setDay} onTime={setTime} />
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
