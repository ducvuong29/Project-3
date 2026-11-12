import type { ErrorCode } from "@/lib/api-types";
import { CITIZEN_ASK } from "@/lib/strings";

type FailureTurnProps = {
  cause: ErrorCode | null;
  canRetry: boolean;
  busy: boolean;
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
  onRetry,
}: FailureTurnProps) {
  const line = causeLine(cause);
  return (
    <div
      role="alert"
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface-muted px-4 py-3"
    >
      <h2 className="text-title-xs text-foreground">
        {CITIZEN_ASK.failureHeading}
      </h2>
      {line ? (
        <p className="text-body-sm text-muted-foreground">{line}</p>
      ) : null}
      {canRetry ? (
        <button
          type="button"
          aria-disabled={busy ? "true" : undefined}
          onClick={onRetry}
          className="min-h-touch-target min-w-touch-target self-start rounded-xl border border-border-strong bg-surface px-4 text-label text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
        >
          {CITIZEN_ASK.retry}
        </button>
      ) : null}
    </div>
  );
}
