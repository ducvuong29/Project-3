"use client"

import * as React from "react"
import { CircleAlert, Eye, EyeOff } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"

type PasswordFieldProps = Omit<
  React.ComponentProps<"input">,
  "id" | "type" | "autoComplete" | "aria-invalid"
> & {
  id: string
  label: React.ReactNode
  /** Link on the label row, right side, e.g. a forgot-password link. Follows the input in tab order. */
  labelAction?: React.ReactNode
  autoComplete: "current-password" | "new-password"
  hint?: string
  error?: string
  /** Accessible names of the toggle, one pair per field, e.g. "Show new password" / "Hide new password". */
  showLabel: string
  hideLabel: string
}

// One password input with its own show/hide toggle. The wrapper holds only the
// input and the toggle, so the eye stays put when a hint or error appears below.
// Each instance owns its visibility state. Changing `type` keeps the value.
function PasswordField({
  id,
  label,
  labelAction,
  hint,
  error,
  showLabel,
  hideLabel,
  className,
  ...inputProps
}: PasswordFieldProps) {
  const [visible, setVisible] = React.useState(false)
  const errorId = `${id}-error`
  const hintId = `${id}-hint`
  const describedBy = [error ? errorId : null, hint ? hintId : null].filter(Boolean).join(" ")
  const Icon = visible ? EyeOff : Eye

  return (
    <div
      data-slot="password-field"
      className={cn("grid grid-cols-[1fr_auto] gap-x-3 gap-y-2", className)}
    >
      <Label htmlFor={id} className="col-start-1 row-start-1 self-center">
        {label}
      </Label>
      <div className="relative col-span-2 row-start-2">
        <Input
          {...inputProps}
          id={id}
          type={visible ? "text" : "password"}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={describedBy || undefined}
          className="pr-13"
        />
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={visible ? hideLabel : showLabel}
          aria-pressed={visible}
          aria-controls={id}
          // A mouse press must not pull focus (and the caret) out of the input.
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => setVisible((value) => !value)}
          disabled={inputProps.disabled}
          className="absolute top-0.5 right-0.5 hover:bg-transparent active:bg-transparent"
        >
          <Icon aria-hidden="true" className="size-5" />
        </Button>
      </div>
      {error ? (
        <p
          id={errorId}
          role="alert"
          className="col-span-2 flex items-start gap-1 text-caption text-destructive"
        >
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      ) : null}
      {hint ? (
        <p id={hintId} className="col-span-2 text-caption text-muted-foreground">
          {hint}
        </p>
      ) : null}
      {labelAction ? <div className="col-start-2 row-start-1 self-center">{labelAction}</div> : null}
    </div>
  )
}

export { PasswordField }
export type { PasswordFieldProps }
