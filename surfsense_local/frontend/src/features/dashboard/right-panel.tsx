import { useState, type ReactNode } from "react"

import { ColumnHeader } from "@/components/ui/column-header"
import { useStartupReveal } from "@/features/startup/use-startup-reveal"
import { intl } from "@/i18n/intl"
import { cn } from "@/lib/utils"

import { readStudioPanelOpen, writeStudioPanelOpen } from "./chrome-prefs"
import { PanelCollapseButton } from "./panel-collapse-button"

// The right column: Studio's generate control sits above the artifact
// list, and an inspected citation or artifact swaps out for the whole panel.
// There used to be a Sources tab here too — sources now live in the left
// sidebar, so this panel has exactly one thing to show and no switcher.
export function RightPanel({
  inspect,
  todos,
  studio,
  artifacts,
  toggle,
}: {
  inspect: ReactNode
  /** The to-do panel, above Studio; absent where the column has no room for it. */
  todos?: ReactNode
  studio: ReactNode
  artifacts: ReactNode
  /** Room on Studio's heading line for what sits in its corner; a preview's header has none. */
  toggle?: ReactNode
}) {
  const reveal = useStartupReveal()
  const [studioOpen, setStudioOpen] = useState(readStudioPanelOpen)
  if (inspect) return inspect

  // Studio folds only beside a to-do panel: alone in the column it has nothing to give room to.
  const foldable = todos !== undefined
  const shown = studioOpen || !foldable
  const flip = () => {
    setStudioOpen(!studioOpen)
    writeStudioPanelOpen(!studioOpen)
  }

  return (
    <aside
      className="flex h-full min-h-0 min-w-0 flex-col gap-5 overflow-hidden border-l bg-background select-none"
      aria-label={intl.formatMessage({
        id: "dashboard_right_panel_aria",
        defaultMessage: "Workspace artifacts",
      })}
    >
      {todos}
      {/* Studio on its own half, so the to-do panel above it and a fold of
          either only change how tall this section is. */}
      <div
        className={cn(
          "flex min-h-0 flex-col gap-5",
          shown ? "flex-1" : "shrink-0"
        )}
      >
        {/* Same heading, spacing and placement as the left sidebar's
          "SurfSense" header — Studio's format cards start exactly where
          "New chat" does over there, so they don't need a heading of
          their own. */}
        <header className="shrink-0">
          <ColumnHeader className="justify-between">
            <h2 className="truncate px-1 font-heading text-lg font-medium text-foreground select-none">
              Studio
            </h2>
            {foldable ? (
              <PanelCollapseButton
                open={studioOpen}
                collapseLabel={intl.formatMessage({
                  id: "dashboard_right_panel_studio_collapse_aria",
                  defaultMessage: "Collapse Studio",
                })}
                expandLabel={intl.formatMessage({
                  id: "dashboard_right_panel_studio_expand_aria",
                  defaultMessage: "Expand Studio",
                })}
                onToggle={flip}
              />
            ) : null}
            {toggle}
          </ColumnHeader>
          {shown ? (
            <div {...reveal} className={cn("px-3 pt-2", reveal.className)}>
              {studio}
            </div>
          ) : null}
        </header>
        {shown ? (
          <div
            {...reveal}
            className={cn(
              "min-h-0 min-w-0 flex-1 overflow-hidden px-3",
              reveal.className
            )}
          >
            {artifacts}
          </div>
        ) : null}
      </div>
    </aside>
  )
}
