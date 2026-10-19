"use client";

/**
 * AnswerCard — Surface B, all three trust states plus the Version Note.
 *
 * Contracts implemented (do not loosen without updating the spines):
 * - EXPERIENCE.md §Component Contracts → Answer card: h2 trust label, supporting
 *   sentence, status line above the card, citation chips, exception callout,
 *   neutral dashed gap block, native <details> corpus disclosure, static
 *   suggestion list, Version Note, fixed disclaimer.
 * - EXPERIENCE.md §Accessibility Floor: 12px caption floor, 44×44 targets,
 *   citation-chip exception (28px chip per DESIGN; WCAG 2.2 2.5.8 sets the
 *   24px inline-target floor with ≥8px spacing), focus rings, no
 *   color-only meaning, reduced motion respected.
 * - DESIGN.md §Components → Answer card; §Answer states → tinted header band.
 * - memlog: no follow-up suggestions, no exception applicability verdict, no
 *   confidence percentage, refusal is neutral (never red, never an error).
 *
 * The status line and interpretation box sit ABOVE the card in the thread, so
 * this component renders them in a wrapper around the labelled <article>.
 */

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type AnswerVariant = "grounded" | "partial" | "refused";

/** Exact labels from EXPERIENCE.md. Do not paraphrase. */
export const TRUST_LABELS: Record<AnswerVariant, string> = {
  grounded: "Đủ căn cứ",
  partial: "Một phần",
  refused: "Không đủ căn cứ",
};

export interface Citation {
  id: string;
  /** Short visible label, backend-supplied: "Điều 81 k2 · Luật HNGĐ 2014". */
  label: string;
  /** Optional full accessible name. The component appends "Mở nguồn." if absent. */
  accessibleName?: string;
  /** Older document; renders the neutral "Hết hiệu lực" badge. */
  expired?: boolean;
}

export interface Claim {
  id: string;
  text: string;
  citations: Citation[];
}

export interface GapBlock {
  /** Defaults to "Chưa tìm thấy căn cứ" for a nested (partial) gap. */
  heading?: string;
  body: string;
  /** Inline lead for the destinations sentence. */
  askLead?: string;
  ask?: string;
}

export interface AnswerSection {
  id: string;
  title?: string;
  claims: Claim[];
  /** Optional gap nested under this section (partial answers). */
  gap?: GapBlock;
}

export interface ExceptionCallout {
  heading: string;
  body: string;
  citations?: Citation[];
}

export interface SuggestionItem {
  id: string;
  text: string;
  icon?: "office" | "court" | "lawyer";
}

export interface SuggestionList {
  /** Always rendered under the locked heading "Bạn nên hỏi". */
  items: SuggestionItem[];
}

export interface CorpusDocument {
  id: string;
  title: string;
  scope?: string;
}

export interface CorpusDisclosure {
  documents: CorpusDocument[];
}

export interface VersionNote {
  title: string;
  body: string;
  actionLabel: string;
  onAction?: () => void;
}

export interface AnswerCardProps {
  variant: AnswerVariant;
  /** Backend-supplied label; defaults to the exact contract label. */
  label?: string;
  supportingSentence: string;
  statusLine: string;
  /** Content only — the component renders the "Hiểu câu hỏi là:" lead. */
  interpretation?: string;
  sections?: AnswerSection[];
  /** Card-level gap, used by the refused state (no sections). */
  gap?: GapBlock;
  exception?: ExceptionCallout;
  suggestions?: SuggestionList;
  corpusDisclosure?: CorpusDisclosure;
  versionNote?: VersionNote;
  disclaimer: string;
  selectedCitationId?: string | null;
  onCitationSelect?: (citation: Citation) => void;
  onHelp?: () => void;
  helpLabel?: string;
  className?: string;
}

type Tone = {
  /** Header band tint + its same-family rule (visual imports; no named DESIGN token). */
  header: string;
  /** Trust label and glyph color. */
  label: string;
};

const TRUST_TONES: Record<AnswerVariant, Tone> = {
  grounded: { header: "bg-ok-tint border-[#CFE3D7]", label: "text-ok" },
  partial: { header: "bg-warn-tint border-[#EED9AE]", label: "text-warn" },
  refused: { header: "bg-refuse-tint border-[#D8DADE]", label: "text-refuse" },
};

/**
 * Desktop means a persistent source column exists (≥1280).
 * At 1024–1279 the source opens as an overlay, so chips must expose
 * aria-haspopup="dialog" instead of aria-pressed.
 */
function useIsDesktop() {
  const [isDesktop, setIsDesktop] = React.useState(false);

  React.useEffect(() => {
    const query = window.matchMedia("(min-width: 1280px)");
    const update = () => setIsDesktop(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);

  return isDesktop;
}

/* --------------------------------------------------------------------------
 * Inline icons (no extra icon dependency; swap for lucide-react if preferred)
 * ------------------------------------------------------------------------ */

type IconProps = React.SVGProps<SVGSVGElement>;

function iconProps(className?: string): IconProps {
  return {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
    focusable: "false",
    className,
  };
}

function TrustGlyph({ variant, className }: { variant: AnswerVariant; className?: string }) {
  if (variant === "grounded") {
    return (
      <svg {...iconProps(className)}>
        <circle cx="12" cy="12" r="9" />
        <path d="m8 12.5 2.5 2.5 5-5.5" />
      </svg>
    );
  }
  if (variant === "partial") {
    return (
      <svg {...iconProps(className)}>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor" stroke="none" />
      </svg>
    );
  }
  return (
    <svg {...iconProps(className)}>
      <circle cx="12" cy="12" r="9" />
      <path d="m6 6 12 12" />
    </svg>
  );
}

function CheckIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="m5 12 4 4L19 6" />
    </svg>
  );
}

function SearchMinusIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-4-4" />
      <path d="M8 11h6" />
    </svg>
  );
}

function WarningIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="M10.3 4.3 2.6 18a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0z" />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </svg>
  );
}

function ChevronDownIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="m6 9 6 6 6-6" />
    </svg>
  );
}

function BuildingIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="M3 21h18" />
      <path d="M5 21V8l7-5 7 5v13" />
      <path d="M9 21v-6h6v6" />
    </svg>
  );
}

function PersonIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <circle cx="12" cy="8" r="4" />
      <path d="M5 21c0-3.5 3.1-6 7-6s7 2.5 7 6" />
    </svg>
  );
}

/* --------------------------------------------------------------------------
 * Citation chip
 * ------------------------------------------------------------------------ */

function CitationChip({
  citation,
  selected,
  isDesktop,
  onSurface = false,
  onSelect,
}: {
  citation: Citation;
  selected: boolean;
  isDesktop: boolean;
  /** Exception callout sits on warn tint; the chip keeps its white fill. */
  onSurface?: boolean;
  onSelect?: (citation: Citation) => void;
}) {
  // Screen readers hear "Điều 81 k2, Luật HNGĐ 2014. Mở nguồn." (or
  // "… Hết hiệu lực. Mở nguồn." for an older document).
  const accessibleName =
    citation.accessibleName ??
    `${citation.label.replace(/\s*·\s*/g, ", ")}.${
      citation.expired ? " Hết hiệu lực." : ""
    } Mở nguồn.`;

  return (
    <button
      type="button"
      // aria-pressed only when a persistent source column exists. Below 1280
      // the source is an overlay: the chip opens a dialog instead.
      aria-pressed={isDesktop ? selected : undefined}
      aria-haspopup={isDesktop ? undefined : "dialog"}
      aria-label={accessibleName}
      onClick={() => onSelect?.(citation)}
      className={cn(
        // Chip exception: 28px min height (DESIGN §citation-chip), above the
        // WCAG 2.5.8 24px inline floor; 12px/600, 1px border-strong,
        // 8px between adjacent chips (mx-1 on each side), radius 8px.
        "mx-1 my-0.5 inline-flex min-h-7 items-center gap-1.5 whitespace-nowrap rounded-sm border border-border-strong bg-primary-tint px-2 py-1 align-middle text-xs font-semibold leading-tight text-primary transition-colors hover:bg-primary-tint-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2",
        onSurface && "bg-surface hover:bg-primary-tint",
        selected && isDesktop && "border-[1.5px] border-primary bg-primary-tint-strong font-bold",
      )}
    >
      <span>{citation.label}</span>
      {citation.expired ? (
        <Badge
          variant="outline"
          className="h-5 rounded-full border-transparent bg-refuse-tint px-1.5 text-xs font-semibold text-refuse"
        >
          Hết hiệu lực
        </Badge>
      ) : null}
    </button>
  );
}

/* --------------------------------------------------------------------------
 * Table-free pieces of the card body
 * ------------------------------------------------------------------------ */

function GapBlockView({ gap, nested = false }: { gap: GapBlock; nested?: boolean }) {
  const headingId = React.useId();
  const Heading = nested ? "h4" : "h3";
  const headingText = gap.heading ?? "Chưa tìm thấy căn cứ";
  const hasHeading = nested || Boolean(gap.heading);

  return (
    <section
      aria-labelledby={hasHeading ? headingId : undefined}
      aria-label={hasHeading ? undefined : "Nội dung từ chối"}
      className="flex flex-col gap-2 rounded-lg border-[1.5px] border-dashed border-gap-border bg-surface-muted p-3.5"
    >
      {hasHeading ? (
        <>
          <Heading
            id={headingId}
            className="flex items-center gap-2 text-sm font-semibold leading-snug text-refuse"
          >
            <SearchMinusIcon className="size-[18px] shrink-0" />
            {headingText}
          </Heading>
          <p className="m-0 text-sm leading-relaxed text-foreground">{gap.body}</p>
        </>
      ) : (
        <div className="flex items-start gap-2.5">
          <SearchMinusIcon className="mt-0.5 size-[18px] shrink-0 text-refuse" />
          <p className="m-0 text-[15px] leading-relaxed text-foreground">{gap.body}</p>
        </div>
      )}
      {gap.ask ? (
        <p className="m-0 text-sm leading-relaxed text-foreground">
          <strong className="font-semibold">{gap.askLead ?? "Nên hỏi:"}</strong> {gap.ask}
        </p>
      ) : null}
    </section>
  );
}

function ExceptionView({
  exception,
  isDesktop,
  selectedCitationId,
  onCitationSelect,
}: {
  exception: ExceptionCallout;
  isDesktop: boolean;
  selectedCitationId?: string | null;
  onCitationSelect?: (citation: Citation) => void;
}) {
  const headingId = React.useId();

  return (
    <section
      aria-labelledby={headingId}
      // Warn styling only. No applicability verdict — the body states the rule.
      className="flex flex-col gap-2 rounded-lg bg-warn-tint p-3.5"
    >
      <h3
        id={headingId}
        className="flex items-center gap-1.5 text-sm font-semibold leading-snug text-warn"
      >
        <WarningIcon className="size-4 shrink-0" />
        {exception.heading}
      </h3>
      <p className="m-0 text-sm leading-relaxed text-foreground">{exception.body}</p>
      {exception.citations?.length ? (
        <div>
          {exception.citations.map((citation) => (
            <CitationChip
              key={citation.id}
              citation={citation}
              selected={selectedCitationId === citation.id}
              isDesktop={isDesktop}
              onSurface
              onSelect={onCitationSelect}
            />
          ))}
        </div>
      ) : null}
    </section>
  );
}

function SuggestionListView({ suggestions }: { suggestions: SuggestionList }) {
  const headingId = React.useId();

  return (
    <section
      aria-labelledby={headingId}
      className="flex flex-col gap-2.5 rounded-lg bg-surface-muted p-3.5"
    >
      <h3 id={headingId} className="text-[13px] font-semibold leading-snug text-foreground">
        Bạn nên hỏi
      </h3>
      {/* Static destinations only. No follow-up question buttons. */}
      <ul className="flex list-none flex-col gap-2 p-0">
        {suggestions.items.map((item) => (
          <li
            key={item.id}
            className="flex items-start gap-2 text-sm leading-relaxed text-foreground"
          >
            {item.icon === "lawyer" ? (
              <PersonIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            ) : (
              <BuildingIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            )}
            <span>{item.text}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function CorpusDisclosureView({ disclosure }: { disclosure: CorpusDisclosure }) {
  return (
    // Native details: no custom disclosure JS, collapsed by default.
    <details className="group border-t border-border pt-0.5">
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-2 text-[13px] font-semibold leading-snug text-muted-foreground [&::-webkit-details-marker]:hidden">
        <span>Hệ thống đã tra những văn bản nào?</span>
        <ChevronDownIcon className="size-4 shrink-0 transition-transform group-open:rotate-180 motion-reduce:transition-none" />
      </summary>
      <ul className="m-0 flex list-disc flex-col gap-1.5 py-1 pl-[18px] text-sm leading-relaxed text-foreground">
        {disclosure.documents.map((document) => (
          <li key={document.id}>
            <span className="font-semibold">{document.title}</span>
            {document.scope ? ` — ${document.scope}` : null}
          </li>
        ))}
      </ul>
    </details>
  );
}

function VersionNoteBlock({ note }: { note: VersionNote }) {
  const titleId = React.useId();

  return (
    // Persistent, no dismiss. Warn rule + wash, never red.
    <aside
      aria-labelledby={titleId}
      className="mx-4 mt-3.5 flex flex-col gap-2 rounded-lg border-l-[3px] border-warn bg-warn-tint px-3.5 py-3"
    >
      <h3 id={titleId} className="text-sm font-semibold leading-snug text-warn">
        {note.title}
      </h3>
      <p className="m-0 text-sm leading-relaxed text-foreground">{note.body}</p>
      <Button
        type="button"
        variant="outline"
        onClick={note.onAction}
        className="min-h-11 w-fit rounded-lg border-border-strong bg-surface px-3.5 text-sm font-semibold text-primary hover:bg-primary-tint"
      >
        {note.actionLabel}
      </Button>
    </aside>
  );
}

/* --------------------------------------------------------------------------
 * AnswerCard
 * ------------------------------------------------------------------------ */

export function AnswerCard({
  variant,
  label,
  supportingSentence,
  statusLine,
  interpretation,
  sections,
  gap,
  exception,
  suggestions,
  corpusDisclosure,
  versionNote,
  disclaimer,
  selectedCitationId,
  onCitationSelect,
  onHelp,
  helpLabel = "Nhãn này nghĩa là gì?",
  className,
}: AnswerCardProps) {
  const headingId = React.useId();
  const tone = TRUST_TONES[variant];
  const isDesktop = useIsDesktop();
  const visibleLabel = label ?? TRUST_LABELS[variant];

  return (
    // Wrapper keeps the status line and interpretation above the card, per the
    // Surface B hierarchy. It is NOT a live region; the thread controller owns
    // the single polite announcement ("Đã có câu trả lời. Nhãn: …").
    <section className={cn("flex w-full max-w-[720px] flex-col gap-3", className)}>
      {interpretation ? (
        <div className="rounded-md bg-surface-muted px-3 py-2.5 text-xs leading-relaxed text-muted-foreground">
          <strong className="font-semibold text-foreground">Hiểu câu hỏi là:</strong>{" "}
          {interpretation}
        </div>
      ) : null}

      <div className="flex items-start gap-1.5 text-xs leading-relaxed text-muted-foreground">
        <CheckIcon className="mt-0.5 size-3.5 shrink-0" />
        <span>{statusLine}</span>
      </div>

      <article
        aria-labelledby={headingId}
        data-variant={variant}
        className="overflow-hidden rounded-2xl border border-border bg-surface"
      >
        <header
          className={cn(
            "flex items-start gap-2.5 border-b px-4 py-3.5",
            tone.header,
          )}
        >
          <TrustGlyph
            variant={variant}
            className={cn("mt-0.5 size-[22px] shrink-0", tone.label)}
          />
          <div className="min-w-0 flex-1">
            <h2
              id={headingId}
              className={cn(
                "text-base font-semibold leading-snug md:text-[17px] md:font-bold md:leading-[1.4]",
                tone.label,
              )}
            >
              {visibleLabel}
            </h2>
            <p className="mt-0.5 text-sm leading-relaxed text-foreground">
              {supportingSentence}
            </p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={helpLabel}
            onClick={onHelp}
            className="min-h-11 min-w-11 shrink-0 rounded-full text-foreground hover:bg-transparent"
          >
            <span
              aria-hidden="true"
              className={cn(
                "grid size-8 place-items-center rounded-full border border-border-strong bg-surface text-sm font-semibold",
                tone.label,
              )}
            >
              ?
            </span>
          </Button>
        </header>

        {versionNote ? <VersionNoteBlock note={versionNote} /> : null}

        <div className="flex flex-col gap-3.5 px-4 py-4 text-[15px] leading-relaxed">
          {sections?.map((section) => {
            const sectionHeadingId = section.title ? `${section.id}-heading` : undefined;

            return (
              <section
                key={section.id}
                aria-labelledby={sectionHeadingId}
                className="flex flex-col gap-3.5"
              >
                {section.title ? (
                  <h3
                    id={sectionHeadingId}
                    className="text-sm font-semibold leading-snug text-foreground"
                  >
                    {section.title}
                  </h3>
                ) : null}

                {section.claims.map((claim) => (
                  <p key={claim.id} className="m-0">
                    {claim.text}
                    {claim.citations.map((citation) => (
                      <CitationChip
                        key={citation.id}
                        citation={citation}
                        selected={selectedCitationId === citation.id}
                        isDesktop={isDesktop}
                        onSelect={onCitationSelect}
                      />
                    ))}
                  </p>
                ))}

                {section.gap ? <GapBlockView gap={section.gap} nested /> : null}
              </section>
            );
          })}

          {gap ? <GapBlockView gap={gap} /> : null}

          {exception ? (
            <ExceptionView
              exception={exception}
              isDesktop={isDesktop}
              selectedCitationId={selectedCitationId}
              onCitationSelect={onCitationSelect}
            />
          ) : null}

          {suggestions ? <SuggestionListView suggestions={suggestions} /> : null}

          {corpusDisclosure ? <CorpusDisclosureView disclosure={corpusDisclosure} /> : null}
        </div>

        <footer className="border-t border-border px-4 py-3 text-xs leading-relaxed text-muted-foreground">
          {disclaimer}
        </footer>
      </article>
    </section>
  );
}

export default AnswerCard;
