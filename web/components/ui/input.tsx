import * as React from "react"
import { cn } from "@/lib/utils"

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "h-field min-h-touch-target w-full min-w-0 rounded-control border border-border-strong bg-surface px-3 py-1 text-body transition-[color,border-color,box-shadow] selection:bg-primary selection:text-primary-foreground file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground placeholder:text-subtle-foreground disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50",
        "hover:border-foreground focus-visible:border-primary/60 aria-invalid:border-destructive",
        className
      )}
      {...props}
    />
  )
}

export { Input }
