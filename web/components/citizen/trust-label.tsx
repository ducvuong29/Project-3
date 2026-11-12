import type { TrustVariant } from "@/lib/citizen/answer";
import { ANSWER_CARD, CITIZEN_HEADER, TRUST_LEGEND } from "@/lib/strings";

const TONE: Record<TrustVariant, { band: string; tone: string }> = {
  fully: { band: "bg-ok-tint text-ok border-ok/30", tone: "ok" },
  partial: { band: "bg-warn-tint text-warn border-warn/30", tone: "warn" },
  refused: { band: "bg-refuse-tint text-refuse border-refuse/30", tone: "refuse" },
};

// The design spec marks decorative glyphs focusable="false" (legacy IE/SVG
// attribute); React types it for SVG only, so it is spread in.
const DECORATIVE = { focusable: "false" };

type TrustLabelProps = {
  variant: TrustVariant;
  label: string;
  text: string;
  headingId: string;
  onHelp: (trigger: HTMLElement) => void;
};

// Tinted header band: glyph + label (h2) + backend sentence, with the "?".
export function TrustLabel({
  variant,
  label,
  text,
  headingId,
  onHelp,
}: TrustLabelProps) {
  const tone = TONE[variant];
  const glyph =
    TRUST_LEGEND.rows.find((row) => row.tone === tone.tone)?.glyph ?? "";
  return (
    <div className={`flex items-start gap-3 border-b px-4 py-3 ${tone.band}`}>
      <span
        aria-hidden="true"
        {...DECORATIVE}
        className="pt-0.5 text-2xl leading-none"
      >
        {glyph}
      </span>
      <div className="min-w-0 flex-1">
        <h2 id={headingId} className="text-title-sm md:text-title">
          {label}
        </h2>
        <p className="mt-1 text-body-sm break-words whitespace-pre-wrap text-foreground">
          {text}
        </p>
      </div>
      <button
        type="button"
        aria-label={ANSWER_CARD.helpLabel}
        aria-haspopup="dialog"
        className="flex size-11 min-h-touch-target min-w-touch-target shrink-0 items-center justify-center rounded-full border border-border-strong bg-surface text-title-sm text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
        onClick={(event) => onHelp(event.currentTarget)}
      >
        {CITIZEN_HEADER.helpGlyph}
      </button>
    </div>
  );
}
