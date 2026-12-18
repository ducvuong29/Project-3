import type {
  AskEventClaim,
  AskEventGap,
  AskEventParts,
  StatusCounts,
} from "@/lib/api-types";
import { ANSWER_CARD, TRUST_LEGEND } from "@/lib/strings";

// What the answer card reads from a claim or gap. A live stream event and a
// stored message (reopened conversation) both satisfy it.
export type DisplayClaim = Pick<
  AskEventClaim,
  "claim_id" | "part_id" | "text" | "verdict" | "kind" | "citations"
>;
export type DisplayGap = Pick<AskEventGap, "kind" | "text"> & {
  part_id?: string | null;
};

export type TrustVariant = "fully" | "partial" | "refused";

const TONE_VARIANT: Record<string, TrustVariant> = {
  ok: "fully",
  warn: "partial",
  refuse: "refused",
};

function normalize(text: string): string {
  return text.normalize("NFC").replace(/\s+/g, " ").trim();
}

// The variant comes only from the backend label matching a registry label;
// anything else is a contract problem and returns null (never guessed).
export function trustVariant(
  label: string,
): { variant: TrustVariant; label: string } | null {
  const wanted = normalize(label);
  for (const row of TRUST_LEGEND.rows) {
    if (normalize(row.label) === wanted) {
      return { variant: TONE_VARIANT[row.tone], label: row.label };
    }
  }
  return null;
}

// N in the status line: distinct cited Articles across all claims (no contract field).
export function citedArticleCount(claims: DisplayClaim[]): number {
  const keys = new Set<string>();
  for (const claim of claims) {
    for (const citation of claim.citations) {
      keys.add(`${citation.law_id}#${citation.article_id}`);
    }
  }
  return keys.size;
}

export function statusLine(
  counts: StatusCounts | null,
  variant: TrustVariant,
  claims: DisplayClaim[],
): string | null {
  if (!counts) return null;
  if (variant === "refused") {
    return counts.segments_retrieved === 0
      ? ANSWER_CARD.statusLineEmpty
      : ANSWER_CARD.statusLineRefused(
          counts.segments_retrieved,
          counts.docs_retrieved,
        );
  }
  // Exception claims qualify the answer; they are not part of its cited basis.
  return ANSWER_CARD.statusLine(
    counts.articles_checked,
    citedArticleCount(claims.filter((claim) => claim.kind !== "exception")),
  );
}

export type ClaimRun = {
  partId: string;
  title: string | null;
  claims: DisplayClaim[];
};

// Consecutive runs by part_id in stream order. Returns null unless at least
// two distinct parts appear, in which case claims stay plain paragraphs.
export function groupRuns(
  claims: DisplayClaim[],
  parts: AskEventParts["parts"],
): ClaimRun[] | null {
  if (new Set(claims.map((claim) => claim.part_id)).size < 2) return null;
  const runs: ClaimRun[] = [];
  for (const claim of claims) {
    const last = runs.at(-1);
    if (last && last.partId === claim.part_id) {
      last.claims.push(claim);
    } else {
      const part = parts.find((item) => item.part_id === claim.part_id);
      runs.push({
        partId: claim.part_id,
        title: part ? part.text : null,
        claims: [claim],
      });
    }
  }
  return runs;
}

export function isCountingGap(gap: DisplayGap): boolean {
  return gap.kind === "part_not_found" || gap.kind === "claim_dropped";
}

export function isNoteGap(gap: DisplayGap): boolean {
  return gap.kind === "domain_limited" || gap.kind === "pages_unindexed";
}
