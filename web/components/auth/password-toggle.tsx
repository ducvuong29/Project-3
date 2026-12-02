import { Eye, EyeOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { REGISTER } from "@/lib/auth/strings";
import { cn } from "@/lib/utils";

// Icon button that sits inside a FormField (its `action` slot). The accessible
// name flips with the state, so there is no aria-pressed on top of it.
// `labelled` shows the name as text for a toggle that governs several fields
// and sits below them, where a bare icon would not say what it controls.
export function PasswordToggle({
  visible,
  onToggle,
  labelled = false,
  className,
}: {
  visible: boolean;
  onToggle: () => void;
  labelled?: boolean;
  className?: string;
}) {
  const Icon = visible ? EyeOff : Eye;
  const name = visible ? REGISTER.hidePassword : REGISTER.showPassword;
  return (
    <Button
      type="button"
      variant="ghost"
      size={labelled ? "default" : "icon"}
      aria-label={labelled ? undefined : name}
      className={cn(labelled && "text-primary", className)}
      onClick={onToggle}
    >
      <Icon aria-hidden="true" />
      {labelled ? name : null}
    </Button>
  );
}
