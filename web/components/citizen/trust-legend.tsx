import { CircleCheck, CircleSlash, Contrast } from "lucide-react";

import { TRUST_LEGEND } from "@/lib/strings";

type Tone = (typeof TRUST_LEGEND.rows)[number]["tone"];

const TONE_ICON = {
  ok: CircleCheck,
  warn: Contrast,
  refuse: CircleSlash,
} as const;

const TONE_CLASS: Record<Tone, string> = {
  ok: "text-ok",
  warn: "text-warn",
  refuse: "text-refuse",
};

// Line icon for a trust tone. Decorative: the text label always sits beside it,
// so meaning never rests on the icon or its color.
export function TrustIcon({
  tone,
  className = "",
}: {
  tone: Tone;
  className?: string;
}) {
  const Icon = TONE_ICON[tone];
  return (
    <Icon
      aria-hidden="true"
      focusable="false"
      strokeWidth={1.5}
      className={`size-4 shrink-0 ${className}`}
    />
  );
}

export function LegendRows() {
  return (
    <ul className="flex flex-col gap-2">
      {TRUST_LEGEND.rows.map((row) => (
        <li key={row.tone} className="flex gap-2 text-body-sm">
          <TrustIcon
            tone={row.tone}
            className={`mt-1 ${TONE_CLASS[row.tone]}`}
          />
          <p>
            <span className="font-semibold">{row.label}</span>
            {` — ${row.text}`}
          </p>
        </li>
      ))}
    </ul>
  );
}

// Static, always-visible card on the empty state (DESIGN trust-legend; the
// guest legend is persistent, not dismissible). The label-help dialog reuses
// LegendRows, so the three rows stay identical wherever they appear.
export function TrustLegend() {
  return (
    <section
      aria-labelledby="trust-legend-heading"
      className="rounded-lg border border-border bg-surface p-4 text-left"
    >
      <h2
        id="trust-legend-heading"
        className="text-body-sm font-semibold text-muted-foreground"
      >
        {TRUST_LEGEND.heading}
      </h2>
      <div className="mt-2">
        <LegendRows />
      </div>
    </section>
  );
}
