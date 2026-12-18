import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"
import { Slot } from "radix-ui"

// One control radius (rounded-control, 10px), named transitions only, and every
// state visible inside the palette. Text buttons carry no heavy outline (owner
// decision 2026-11-23); fields keep border-border-strong. The focus ring is
// global (globals.css :focus-visible), never restyled here.
// Press feedback: scale 0.98 for the fast (120ms) duration, transform only.
const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-control text-body-sm font-medium whitespace-nowrap transition-[color,background-color,border-color,box-shadow,opacity,transform] active:scale-98 motion-reduce:transition-none motion-reduce:active:scale-100 disabled:pointer-events-none disabled:opacity-50 aria-disabled:cursor-not-allowed aria-disabled:opacity-50 aria-invalid:border-destructive [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        // primary is the action colour; "default" is kept as its alias.
        default:
          "bg-primary text-primary-foreground hover:bg-primary/90 active:bg-primary/80",
        primary:
          "bg-primary text-primary-foreground hover:bg-primary/90 active:bg-primary/80",
        destructive:
          "bg-destructive text-destructive-foreground hover:bg-destructive/90 active:bg-destructive/80",
        outline:
          "border border-border bg-surface text-foreground hover:bg-surface-muted active:bg-primary-tint",
        secondary:
          "bg-surface-muted text-secondary-foreground hover:bg-primary-tint active:bg-primary-tint-strong",
        ghost:
          "text-foreground hover:bg-primary-tint hover:text-primary active:bg-primary-tint-strong",
        link: "text-primary underline active:scale-100 underline-offset-4 hover:bg-primary-tint active:bg-primary-tint-strong",
        // Filter and sample-question chips. Selected state comes from
        // aria-pressed, aria-current or data-state="on|open|active".
        chip: "border border-border bg-surface-muted text-foreground hover:bg-primary-tint active:bg-primary-tint-strong aria-pressed:border-primary aria-pressed:bg-primary-tint-strong aria-pressed:text-primary aria-[current=true]:border-primary aria-[current=true]:bg-primary-tint-strong aria-[current=true]:text-primary data-[state=on]:border-primary data-[state=on]:bg-primary-tint-strong data-[state=on]:text-primary data-[state=open]:border-primary data-[state=open]:bg-primary-tint-strong data-[state=open]:text-primary data-[state=active]:border-primary data-[state=active]:bg-primary-tint-strong data-[state=active]:text-primary",
        // Evidence chips (DESIGN Components/Citation chip): the rest state is
        // deliberately heavier than a text button so it reads as interactive
        // beside body copy; selected adds the 1.5px primary rule, a stronger
        // tint and the check icon the component renders.
        citation:
          "border border-border-strong bg-primary-tint text-primary font-semibold hover:bg-primary-tint-strong active:bg-primary-tint-strong aria-pressed:border-primary aria-pressed:border-150 aria-pressed:bg-primary-tint-strong",
      },
      size: {
        default: "min-h-touch-target px-4 py-2 has-[>svg]:px-3",
        xs: "h-6 pointer-coarse:min-h-touch-target gap-1 px-2 text-caption has-[>svg]:px-1.5 [&_svg:not([class*='size-'])]:size-3",
        sm: "h-8 pointer-coarse:min-h-touch-target gap-1.5 px-3 has-[>svg]:px-2.5",
        lg: "min-h-12 px-6 has-[>svg]:px-4",
        // Touch targets: 44px (small sizes grow to 44px on coarse pointers) (spec min) for the standard icon button.
        icon: "size-touch-target",
        "icon-xs": "size-6 pointer-coarse:size-touch-target [&_svg:not([class*='size-'])]:size-3",
        "icon-sm": "size-8 pointer-coarse:size-touch-target",
        "icon-lg": "size-12",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
  }) {
  const Comp = asChild ? Slot.Root : "button"

  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

export { Button, buttonVariants }
