import { useState, type ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { ColumnHeader } from "@/components/ui/column-header"
import { ChevronDownIcon } from "@/components/ui/icons"
import { Skeleton } from "@/components/ui/skeleton"
import {
  readTodoPanelOpen,
  writeTodoPanelOpen,
} from "@/features/dashboard/chrome-prefs"
import { intl } from "@/i18n/intl"
import { cn } from "@/lib/utils"

import { AddTodoForm } from "./add-todo-form"
import { BoardView } from "./board-view"
import { useBoard } from "./use-todos"

/** The to-do list in a column: the dialog's add box and sections, folded to its heading on request. */
export function TodoPanel({ toggle }: { toggle?: ReactNode }) {
  const [open, setOpen] = useState(readTodoPanelOpen)
  const board = useBoard().data
  const title = intl.formatMessage({
    id: "todos_dialog_title",
    defaultMessage: "To-do",
  })

  const flip = () => {
    setOpen(!open)
    writeTodoPanelOpen(!open)
  }

  return (
    <section
      aria-label={title}
      className={cn("flex min-h-0 flex-col", open ? "flex-1" : "shrink-0")}
    >
      <ColumnHeader className="justify-between">
        <h2 className="truncate px-1 font-heading text-lg font-medium text-foreground select-none">
          {title}
        </h2>
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-expanded={open}
            aria-label={
              open
                ? intl.formatMessage({
                    id: "todos_panel_collapse_aria",
                    defaultMessage: "Collapse to-do",
                  })
                : intl.formatMessage({
                    id: "todos_panel_expand_aria",
                    defaultMessage: "Expand to-do",
                  })
            }
            onClick={flip}
          >
            <ChevronDownIcon className={cn(!open && "-rotate-90")} />
          </Button>
          {/* Last, where the corner toggle is pinned over this line's end. */}
          {toggle}
        </div>
      </ColumnHeader>
      {open ? (
        <div className="flex min-h-0 flex-1 flex-col gap-3 px-3 select-none">
          <AddTodoForm />
          {board === undefined ? (
            <Skeleton className="h-24 w-full" />
          ) : (
            <BoardView board={board} />
          )}
        </div>
      ) : null}
    </section>
  )
}
