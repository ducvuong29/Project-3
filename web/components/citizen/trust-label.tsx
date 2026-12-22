import { TrustIcon } from "@/components/citizen/trust-legend";
import type { TrustVariant } from "@/lib/citizen/answer";
import { ANSWER_CARD } from "@/lib/strings";

const TONE: Record<TrustVariant, { band: string; tone: "ok" | "warn" | "refuse" }> = {
  fully: { band: "bg-ok-tint text-ok border-ok/30", tone: "ok" },
  partial: { band: "bg-warn-tint text-warn border-warn/30", tone: "warn" },
  refused: { band: "bg-refuse-tint text-refuse border-refuse/30", tone: "refuse" },
};

type TrustLabelProps = {
  variant: TrustVariant;
  label: string;
  text: string;
  headingId: string;
};

// Tinted header band: icon + label (h2) + backend sentence, the scope note on
// a fully grounded answer. Partial and refused answers carry their
// disclaimers at section level instead of repeating the note here.
export function TrustLabel({
  variant,
  label,
  text,
  headingId,
}: TrustLabelProps) {
  const tone = TONE[variant];
  return (
    <div className={`flex items-start gap-3 border-b px-4 py-3 ${tone.band}`}>
      <div className="min-w-0 flex-1">
        <h2
          id={headingId}
          className="flex items-center gap-2 text-body font-semibold md:text-title"
        >
          <TrustIcon tone={tone.tone} />
          {label}
        </h2>
        <p className="mt-1 text-body-sm break-words whitespace-pre-wrap text-foreground">
          {text}
        </p>
        {variant === "fully" ? (
          <p className="mt-1 text-caption text-muted-foreground">
            {ANSWER_CARD.scopeNote}
          </p>
        ) : null}
      </div>
    </div>
  );
}
