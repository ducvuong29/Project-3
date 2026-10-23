import { CircleAlert } from "lucide-react";
import type { Ref } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";

// Form-level error. Focusable so the caller can move focus to it.
export function AlertMessage({ message, ref }: { message: string; ref?: Ref<HTMLDivElement> }) {
  return (
    <Alert variant="destructive" tabIndex={-1} ref={ref}>
      <CircleAlert aria-hidden="true" />
      <AlertDescription>{message}</AlertDescription>
    </Alert>
  );
}
