import { Eye, EyeOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { REGISTER } from "@/lib/auth/strings";

// Icon button that sits inside a FormField (its `action` slot). The accessible
// name flips with the state, so there is no aria-pressed on top of it.
export function PasswordToggle({
  visible,
  onToggle,
}: {
  visible: boolean;
  onToggle: () => void;
}) {
  const Icon = visible ? EyeOff : Eye;
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      aria-label={visible ? REGISTER.hidePassword : REGISTER.showPassword}
      onClick={onToggle}
    >
      <Icon aria-hidden="true" />
    </Button>
  );
}
