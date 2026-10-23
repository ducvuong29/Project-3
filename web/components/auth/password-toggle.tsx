import { Eye, EyeOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { REGISTER } from "@/lib/auth/strings";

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
      className="min-h-touch-target self-start"
      onClick={onToggle}
    >
      <Icon aria-hidden="true" />
      {visible ? REGISTER.hidePassword : REGISTER.showPassword}
    </Button>
  );
}
