type OutcomePlaceholderProps =
  | { kind: "final"; emoji: string; label: string; text: string }
  | { kind: "message"; text: string };

// Neutral terminal turn until Story 3.11 replaces it with the answer card or
// the failure turn. Backend text is rendered verbatim and nothing else.
export function OutcomePlaceholder(props: OutcomePlaceholderProps) {
  return (
    <div className="rounded-lg border border-border bg-surface-muted px-4 py-3">
      {props.kind === "final" ? (
        <>
          <p className="flex flex-wrap items-baseline gap-2">
            <span aria-hidden="true" className="text-title-sm">
              {props.emoji}
            </span>
            <span className="text-title-xs text-foreground">{props.label}</span>
          </p>
          <p className="mt-1 text-body-sm break-words whitespace-pre-wrap text-foreground">
            {props.text}
          </p>
        </>
      ) : (
        <p className="text-body-sm break-words whitespace-pre-wrap text-foreground">
          {props.text}
        </p>
      )}
    </div>
  );
}
