import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";

// aria-disabled (never disabled) keeps focus on the button while it is busy.
export function ResendButton({
  label,
  inactive,
  pending,
  onClick,
}: {
  label: string;
  inactive: boolean;
  pending: boolean;
  onClick: () => void;
}) {
  return (
    <Button
      type="button"
      variant="outline"
      className="w-full min-h-12"
      aria-disabled={inactive || pending ? "true" : undefined}
      onClick={onClick}
    >
      {pending ? <Loader2 aria-hidden="true" className="animate-spin" /> : null}
      {label}
    </Button>
  );
}
