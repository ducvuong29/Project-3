import { CircleAlert } from "lucide-react";
import type { ReactNode, Ref } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";

// Form-level error. Focusable so the caller can move focus to it. `action`
// (a link) renders inside the alert, under the message.
export function AlertMessage({
  message,
  action,
  ref,
}: {
  message: string;
  action?: ReactNode;
  ref?: Ref<HTMLDivElement>;
}) {
  return (
    <Alert variant="destructive" tabIndex={-1} ref={ref}>
      <CircleAlert aria-hidden="true" />
      <AlertDescription>{message}</AlertDescription>
      {action ? <div className="col-start-2">{action}</div> : null}
    </Alert>
  );
}
