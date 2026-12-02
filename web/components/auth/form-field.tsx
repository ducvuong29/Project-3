import { CircleAlert } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import { REGISTER } from "@/lib/auth/strings";

type FormFieldProps = Omit<ComponentProps<typeof Input>, "id"> & {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  // Control placed inside the field's right edge (the password toggle).
  action?: ReactNode;
  // Link shown at the right of the label row. It follows the input in DOM
  // order (tab order: input, then link) and is placed on the label row by grid.
  labelAction?: ReactNode;
};

export function FormField({ id, label, error, hint, action, labelAction, className, ...inputProps }: FormFieldProps) {
  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;
  const describedBy = [error ? errorId : null, hint ? hintId : null]
    .filter(Boolean)
    .join(" ");
  return (
    <div className={cn("flex flex-col gap-2", labelAction && "grid grid-cols-[1fr_auto] gap-x-3")}>
      <Label
        htmlFor={id}
        className={cn("text-label", labelAction && "col-start-1 row-start-1 self-center")}
      >
        {label}
        {REGISTER.required}
      </Label>
      <div className={cn("relative", labelAction && "col-span-2 row-start-2")}>
        <Input
          id={id}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={describedBy || undefined}
          className={cn(action && "min-h-12 pr-14", className)}
          {...inputProps}
        />
        {action ? <div className="absolute top-0.5 right-0.5">{action}</div> : null}
      </div>
      {error ? (
        <p
          id={errorId}
          role="alert"
          className={cn(
            "flex items-start gap-1 text-caption text-destructive",
            labelAction && "col-span-2",
          )}
        >
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      ) : null}
      {hint ? (
        <p
          id={hintId}
          className={cn("text-caption text-muted-foreground", labelAction && "col-span-2")}
        >
          {hint}
        </p>
      ) : null}
      {labelAction ? (
        <div className="col-start-2 row-start-1 self-center">{labelAction}</div>
      ) : null}
    </div>
  );
}
