import { Button } from "@/components/ui/button"
import { ChevronDownIcon } from "@/components/ui/icons"
import { cn } from "@/lib/utils"

/** The arrow on a right-column panel's heading that folds it to that line and back. */
export function PanelCollapseButton({
  open,
  collapseLabel,
  expandLabel,
  onToggle,
}: {
  open: boolean
  collapseLabel: string
  expandLabel: string
  onToggle: () => void
}) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      aria-expanded={open}
      aria-label={open ? collapseLabel : expandLabel}
      onClick={onToggle}
    >
      <ChevronDownIcon className={cn(!open && "-rotate-90")} />
    </Button>
  )
}
