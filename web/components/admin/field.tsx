import { CircleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { Label } from "@/components/ui/label";
import { UPLOAD } from "@/lib/strings";
import { cn } from "@/lib/utils";

export type FieldControlProps = {
  id: string;
  "aria-invalid"?: true;
  "aria-describedby"?: string;
};

type FieldProps = {
  id: string;
  label: string;
  error?: string;
  optional?: boolean;
  className?: string;
  children: (control: FieldControlProps) => ReactNode;
};

// Admin wrapper: label + control + inline error. The render prop hands the
// wiring to native inputs, selects and textareas without a new primitive.
export function Field({
  id,
  label,
  error,
  optional = false,
  className,
  children,
}: FieldProps) {
  const errorId = `${id}-error`;
  return (
    <div className={cn("flex min-w-0 flex-col gap-2", className)}>
      <Label htmlFor={id} className="text-label">
        {label}
        {optional ? (
          <span className="font-normal text-muted-foreground">
            {" "}
            ({UPLOAD.optional})
          </span>
        ) : null}
      </Label>
      {children({
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": error ? errorId : undefined,
      })}
      {error ? (
        <p
          id={errorId}
          role="alert"
          className="flex items-start gap-1 text-caption text-destructive"
        >
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      ) : null}
    </div>
  );
}
