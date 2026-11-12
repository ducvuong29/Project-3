// Composer limits shared by the textarea, the counter and the contract test
// that pins MAX_QUESTION_CHARS to openapi.json AskRequest.question.maxLength.
export const MAX_QUESTION_CHARS = 2000;
export const COUNTER_FROM = 1800;

// Story 3.10b wires the signed-in send path and flips this. It stays the guard
// the composer uses to render the send control.
export const ASK_ENABLED = true;

// Counts Unicode code points, matching the API's maxLength. JS `.length`
// counts UTF-16 units, so astral characters would otherwise count twice.
export function questionLength(value: string): number {
  return Array.from(value).length;
}

// NFC first so composed characters count as one, then clamp by code points so
// astral characters never count twice or end as a lone surrogate.
export function clampQuestion(value: string): string {
  return Array.from(value.normalize("NFC"))
    .slice(0, MAX_QUESTION_CHARS)
    .join("");
}

type KeyLike = {
  keyCode?: number;
  nativeEvent?: { isComposing?: boolean };
};

// An Enter that confirms an IME candidate (isComposing or legacy keyCode 229)
// is never a submit gesture.
export function isImeEnter(event: KeyLike): boolean {
  return event.nativeEvent?.isComposing === true || event.keyCode === 229;
}
