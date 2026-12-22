import { apiFetch } from "@/lib/api";
import type {
  ConversationSummary,
  ErrorCode,
  MessageItem,
  MessagePage,
} from "@/lib/api-types";
import { trustVariant } from "@/lib/citizen/answer";
import type { TurnDraft } from "@/lib/citizen/use-ask";
import { formatDateICT } from "@/lib/format";
import { CITIZEN_HISTORY, TRUST_LEGEND } from "@/lib/strings";

const STATUS_TONE = { fully: "ok", partial: "warn", refused: "refuse" } as const;

// One label for the rail, the drawer and /account; null until an answer exists.
export function historyStatusLabel(
  status: ConversationSummary["last_answer_status"],
): string | null {
  if (!status) return null;
  const tone = STATUS_TONE[status];
  return TRUST_LEGEND.rows.find((row) => row.tone === tone)?.label ?? null;
}

const DAY_MS = 86_400_000;

// "Hôm nay", "Hôm qua", "N ngày trước" (< 7 days), then dd/mm/yyyy. Calendar
// days are compared in ICT so a late-evening chat is "today" for the citizen.
export function formatRelativeDate(value: string, now: Date = new Date()): string {
  const then = new Date(value);
  if (Number.isNaN(then.getTime())) return "";
  const ict = (date: Date) => Math.floor((date.getTime() + 7 * 3_600_000) / DAY_MS);
  const days = ict(now) - ict(then);
  if (days <= 0) return CITIZEN_HISTORY.relative.today;
  if (days === 1) return CITIZEN_HISTORY.relative.yesterday;
  if (days < 7) return CITIZEN_HISTORY.relative.daysAgo(days);
  return formatDateICT(value);
}

// 50 messages a page (the API default); a conversation beyond the cap is
// shown from its start with a note rather than fetched without bound.
const MAX_PAGES = 10;

export type StoredConversation = { drafts: TurnDraft[]; truncated: boolean };

const ERROR_CODES = new Set<string>([
  "grounding_unavailable",
  "generation_failed",
  "corpus_mismatch",
  "layout_unavailable",
  "internal",
]);

// Stored messages carry the same display data the live stream builds, minus the
// part titles and the searched-documents list (the API does not store them).
// An assistant message with an error code becomes a failure turn that re-asks
// the question before it; anything unmatched degrades to plain text.
export function messagesToDrafts(items: MessageItem[]): TurnDraft[] {
  const drafts: TurnDraft[] = [];
  let lastQuestion = "";
  for (const item of items) {
    if (item.role === "user") {
      lastQuestion = item.content;
      drafts.push({ kind: "user", text: item.content });
      continue;
    }
    if (item.error_code) {
      drafts.push({
        kind: "failure",
        cause: ERROR_CODES.has(item.error_code)
          ? (item.error_code as ErrorCode)
          : null,
        question: lastQuestion,
        domain: null,
        restored: true,
      });
      continue;
    }
    const payload = item.answer_payload;
    const matched = payload ? trustVariant(payload.trust_summary.label) : null;
    if (payload && matched) {
      drafts.push({
        kind: "answer",
        variant: matched.variant,
        label: matched.label,
        text: payload.trust_summary.text,
        claims: payload.claims,
        gaps: payload.gaps,
        parts: [],
        replay: {
          question: lastQuestion,
          answeredAt: item.created_at,
          corpusAsOf: item.corpus_as_of ?? null,
        },
        final: {
          status_counts: payload.status_counts ?? null,
          suggestions: payload.suggestions,
          follow_ups: payload.follow_ups ?? [],
          interpretation: payload.interpretation ?? null,
          documents_searched: null,
        },
      });
      continue;
    }
    drafts.push({ kind: "text", text: item.content });
  }
  return drafts;
}

// A stored answer is stale when its corpus build predates the current one.
// Both sides compare as calendar dates (the API sends a date or a timestamp);
// an unknown date on either side is never stale.
export function isStaleAnswer(
  corpusAsOf: string | null,
  currentCorpusAsOf: string | null,
): boolean {
  if (!corpusAsOf || !currentCorpusAsOf) return false;
  return corpusAsOf.slice(0, 10) < currentCorpusAsOf.slice(0, 10);
}

export async function loadConversation(
  conversationId: string,
  signal?: AbortSignal,
): Promise<StoredConversation> {
  const items: MessageItem[] = [];
  let cursor: string | null = null;
  let truncated = false;
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const query: string = cursor ? `?cursor=${encodeURIComponent(cursor)}` : "";
    const data: MessagePage = await apiFetch<MessagePage>(
      `/v1/conversations/${conversationId}/messages${query}`,
      { signal },
    );
    items.push(...data.items);
    if (!data.has_more || !data.next_cursor) return { drafts: messagesToDrafts(items), truncated };
    cursor = data.next_cursor;
    truncated = page === MAX_PAGES - 1;
  }
  return { drafts: messagesToDrafts(items), truncated };
}
