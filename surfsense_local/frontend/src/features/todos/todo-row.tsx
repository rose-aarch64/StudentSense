import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { PencilIcon, Trash2Icon } from "@/components/ui/icons"
import { intl } from "@/i18n/intl"
import { cn } from "@/lib/utils"

import type { Todo } from "./api"
import { END_OF_DAY, timeOf } from "./due-fields"
import { EditTodoDialog } from "./edit-todo-dialog"
import { useChangeTodo, useDeleteTodo } from "./use-todos"

/**
 * One task: a checkbox named by its title, then the title with its due date,
 * then a line for its subject, priority and description, then edit and delete.
 * A Canvas subject is a course and a group, long enough to fill a phone's row,
 * so it gets a line of its own and gives way before the title does.
 */
export function TodoRow({ todo }: { todo: Todo }) {
  const change = useChangeTodo()
  const remove = useDeleteTodo()
  const [editing, setEditing] = useState(false)
  const high = todo.priority === "high"

  return (
    <li className="flex items-start gap-2 text-sm touch:min-h-11 touch:gap-3">
      <Checkbox
        className="mt-0.5 touch:mt-2.5 touch:size-6"
        checked={todo.done}
        aria-label={todo.title}
        onCheckedChange={(done) =>
          change.mutate({ id: todo.id, change: { done } })
        }
      />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5 touch:py-2">
        <div className="flex items-baseline gap-2">
          <span
            className={cn(
              "min-w-0 flex-1 truncate",
              todo.done && "text-muted-foreground line-through"
            )}
          >
            {todo.title}
          </span>
          {todo.due_at ? (
            <span className="shrink-0 text-xs text-muted-foreground">
              {intl.formatDate(new Date(todo.due_at), {
                year: "numeric",
                month: "short",
                day: "numeric",
                // The end of the day is the default, so it is left unsaid.
                ...(timeOf(todo.due_at) !== END_OF_DAY && {
                  hour: "numeric",
                  minute: "2-digit",
                }),
              })}
            </span>
          ) : null}
        </div>
        {todo.subject || high || todo.description ? (
          <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
            {todo.subject ? (
              <span className="max-w-full truncate rounded-md bg-muted px-1.5 text-muted-foreground">
                {todo.subject}
              </span>
            ) : null}
            {high ? (
              <span className="shrink-0 font-medium text-destructive">
                {intl.formatMessage({
                  id: "todos_priority_high_mark",
                  defaultMessage: "High priority",
                })}
              </span>
            ) : null}
            {todo.description ? (
              <span className="max-w-full min-w-0 truncate text-muted-foreground">
                {todo.description}
              </span>
            ) : null}
          </div>
        ) : null}
      </div>
      <Button
        type="button"
        variant="ghost"
        size="icon-xs"
        className="shrink-0 text-muted-foreground touch:size-11"
        aria-label={intl.formatMessage(
          { id: "todos_row_edit_aria", defaultMessage: "Edit {title}" },
          { title: todo.title }
        )}
        onClick={() => setEditing(true)}
      >
        <PencilIcon />
      </Button>
      <Button
        type="button"
        variant="ghost"
        size="icon-xs"
        className="shrink-0 text-muted-foreground touch:size-11"
        aria-label={intl.formatMessage(
          { id: "todos_row_delete_aria", defaultMessage: "Delete {title}" },
          { title: todo.title }
        )}
        onClick={() => remove.mutate(todo.id)}
      >
        <Trash2Icon />
      </Button>
      {editing ? (
        <EditTodoDialog todo={todo} onOpenChange={setEditing} />
      ) : null}
    </li>
  )
}
