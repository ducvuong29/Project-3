import { cn } from "@/lib/utils"

// Loading placeholder. The pulse is off under reduced motion; the block stays.
function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="skeleton"
      aria-hidden="true"
      className={cn(
        "rounded-control bg-surface-muted motion-safe:animate-pulse",
        className
      )}
      {...props}
    />
  )
}

export { Skeleton }
