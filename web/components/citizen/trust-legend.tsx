import { TRUST_LEGEND } from "@/lib/strings";

const TONE_CLASS: Record<string, string> = {
  ok: "text-ok",
  warn: "text-warn",
  refuse: "text-refuse",
};

export function LegendRows() {
  return (
    <ul className="flex flex-col gap-2">
      {TRUST_LEGEND.rows.map((row) => (
        <li key={row.tone} className="flex gap-2 text-body-sm">
          <span
            aria-hidden="true"
            className={`text-lg leading-none ${TONE_CLASS[row.tone]}`}
          >
            {row.glyph}
          </span>
          <p>
            <span className="text-title-xs">{row.label}</span>
            {` — ${row.text}`}
          </p>
        </li>
      ))}
    </ul>
  );
}

export function TrustLegend() {
  return (
    <section
      aria-labelledby="trust-legend-heading"
      className="rounded-lg border border-border bg-surface p-3.5"
    >
      <h2 id="trust-legend-heading" className="text-title-xs">
        {TRUST_LEGEND.heading}
      </h2>
      <div className="mt-2">
        <LegendRows />
      </div>
    </section>
  );
}
