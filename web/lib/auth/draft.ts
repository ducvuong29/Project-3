// The question being composed when the session ended. It survives failed login,
// success and expiry; only clearDraft() removes it (Epic 3 calls it after a send).
const KEY = "auth.draft";

export type Draft = { question: string; domain: string | null; returnTo: string };

function isDraft(value: unknown): value is Draft {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.question === "string" &&
    (v.domain === null || typeof v.domain === "string") &&
    typeof v.returnTo === "string"
  );
}

// Corrupt JSON or a wrong shape reads as null and is left in place.
export function readDraft(): Draft | null {
  try {
    const raw = window.sessionStorage.getItem(KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    return isDraft(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

// Epic 3's guest composer calls this before sending the visitor to G3.
export function writeDraft(draft: Draft): void {
  try {
    window.sessionStorage.setItem(KEY, JSON.stringify(draft));
  } catch {
    // Without storage the question is simply not held across sign-in.
  }
}

export function clearDraft(): void {
  try {
    window.sessionStorage.removeItem(KEY);
  } catch {
    // nothing stored, nothing to clear
  }
}
