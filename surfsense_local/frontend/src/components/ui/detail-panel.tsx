import { useEffect, useRef, useState, type ReactNode, type Ref } from "react"

import { Button } from "@/components/ui/button"
import {
  ArrowExpand01Icon,
  ArrowShrink01Icon,
  XIcon,
} from "@/components/ui/icons"
import { intl } from "@/i18n/intl"
import { OverflowTooltip } from "@/components/ui/overflow-tooltip"
import { Separator } from "@/components/ui/separator"
import { ColumnHeader } from "@/components/ui/column-header"
import { cn } from "@/lib/utils"

export function DetailPanel({
  title,
  titleClassName,
  ariaLabel,
  actions,
  onClose,
  closeLabel,
  bodyRef,
  flush = false,
  side = "right",
  fullscreenable = false,
  children,
}: {
  title: string
  titleClassName?: string
  ariaLabel: string
  actions?: ReactNode
  onClose: () => void
  closeLabel: string
  bodyRef?: Ref<HTMLDivElement>
  flush?: boolean
  /** The window edge it opens against; its border faces the content. */
  side?: "left" | "right"
  /** Adds a button that puts the whole panel, header included, in full screen. */
  fullscreenable?: boolean
  children: ReactNode
}) {
  const panelRef = useRef<HTMLElement>(null)
  const [isFullscreen, setIsFullscreen] = useState(false)

  useEffect(() => {
    if (!fullscreenable) return
    const panel = panelRef.current
    // The browser's own event, so leaving with Esc updates the button too.
    const sync = () => setIsFullscreen(document.fullscreenElement === panel)
    document.addEventListener("fullscreenchange", sync)
    return () => {
      document.removeEventListener("fullscreenchange", sync)
      // Closing the panel, or opening another document, must not leave the
      // window full screen with nothing in it.
      if (panel && document.fullscreenElement === panel) {
        void document.exitFullscreen().catch(() => {})
      }
    }
  }, [fullscreenable])

  const toggleFullscreen = () => {
    const panel = panelRef.current
    if (!panel) return
    if (document.fullscreenElement === panel) {
      void document.exitFullscreen().catch(() => {})
    } else {
      // A browser may refuse; nothing changes then, and nothing needs saying.
      void panel.requestFullscreen().catch(() => {})
    }
  }

  return (
    <aside
      ref={panelRef}
      className={cn(
        "flex h-full min-w-0 flex-col bg-background",
        side === "left" ? "border-r" : "border-l"
      )}
      aria-label={ariaLabel}
    >
      <ColumnHeader className="grid grid-cols-[minmax(0,1fr)_auto] gap-3">
        <OverflowTooltip
          label={title}
          side="bottom"
          render={
            <p
              className={cn(
                "min-w-0 truncate text-sm text-muted-foreground",
                titleClassName
              )}
            >
              {title}
            </p>
          }
        />
        <div className="flex items-center gap-1">
          {actions}
          {fullscreenable && document.fullscreenEnabled ? (
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={toggleFullscreen}
              aria-label={
                isFullscreen
                  ? intl.formatMessage({
                      id: "app_detail_panel_fullscreen_exit_aria",
                      defaultMessage: "Exit full screen",
                    })
                  : intl.formatMessage({
                      id: "app_detail_panel_fullscreen_aria",
                      defaultMessage: "Full screen",
                    })
              }
            >
              {isFullscreen ? <ArrowShrink01Icon /> : <ArrowExpand01Icon />}
            </Button>
          ) : null}
          <Separator
            orientation="vertical"
            className="mx-1.5 data-vertical:h-4 data-vertical:w-px data-vertical:self-center"
          />
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label={closeLabel}
          >
            <XIcon />
          </Button>
        </div>
      </ColumnHeader>
      <div
        ref={bodyRef}
        className={cn(
          "min-h-0 flex-1",
          flush ? "overflow-hidden" : "overflow-y-auto px-5 py-4"
        )}
      >
        {children}
      </div>
    </aside>
  )
}
