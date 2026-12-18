import { TrustIcon } from "@/components/citizen/trust-legend";

export type StatusTone = "ok" | "warn" | "refuse";

const TONE_CLASS: Record<StatusTone, string> = {
  ok: "text-ok",
  warn: "text-warn",
  refuse: "text-refuse",
};

// Supplementary line above the card. The glyph shape changes with the label's
// tone, so the line never relies on color alone; the visible text carries it.
export function AnswerStatusLine({
  tone,
  text,
}: {
  tone: StatusTone;
  text: string;
}) {
  return (
    <p
      data-tone={tone}
      className="flex items-center gap-2 text-caption text-muted-foreground"
    >
      <TrustIcon tone={tone} className={TONE_CLASS[tone]} />
      <span>{text}</span>
    </p>
  );
}
