import { Button } from "@/components/ui/button";
import type { ErrorCode } from "@/lib/api-types";
import { CITIZEN_ASK } from "@/lib/strings";

type FailureTurnProps = {
  cause: ErrorCode | null;
  canRetry: boolean;
  busy: boolean;
  // A failure loaded from history is not a new event, so it is not an alert.
  restored?: boolean;
  onRetry: () => void;
};

// The cause line comes only from the registry, keyed by error code; an unknown
// code (or null) has no line. Backend error text is never shown here.
function causeLine(cause: string | null): string | null {
  if (cause === null) return null;
  return Object.prototype.hasOwnProperty.call(CITIZEN_ASK.causes, cause)
    ? CITIZEN_ASK.causes[cause as keyof typeof CITIZEN_ASK.causes]
    : null;
}

// Neutral inline failure turn: never the trust glyph, never red.
export function FailureTurn({
  cause,
  canRetry,
  busy,
  restored = false,
  onRetry,
}: FailureTurnProps) {
  const line = causeLine(cause);
  return (
    <div
      role={restored ? undefined : "alert"}
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface-muted px-4 py-3"
    >
      <h2 className="text-body-sm font-semibold text-foreground">
        {CITIZEN_ASK.failureHeading}
      </h2>
      {line ? (
        <p className="text-body-sm text-muted-foreground">{line}</p>
      ) : null}
      {canRetry ? (
        <Button
          type="button"
          variant="outline"
          aria-disabled={busy ? "true" : undefined}
          onClick={onRetry}
          className="min-h-touch-target min-w-touch-target self-start"
        >
          {CITIZEN_ASK.retry}
        </Button>
      ) : null}
    </div>
  );
}
