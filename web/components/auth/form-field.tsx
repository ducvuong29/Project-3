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
};

export function FormField({ id, label, error, hint, action, className, ...inputProps }: FormFieldProps) {
  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;
  const describedBy = [error ? errorId : null, hint ? hintId : null]
    .filter(Boolean)
    .join(" ");
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id} className="text-label">
        {label}
        {REGISTER.required}
      </Label>
      <div className="relative">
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
        <p id={errorId} role="alert" className="flex items-start gap-1 text-caption text-destructive">
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      ) : null}
      {hint ? (
        <p id={hintId} className="text-caption text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
