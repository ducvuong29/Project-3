"use client";

import { ArrowUp } from "lucide-react";
import type { KeyboardEvent, ReactNode, RefObject } from "react";

import { Button } from "@/components/ui/button";
import {
  ASK_ENABLED,
  COUNTER_FROM,
  clampQuestion,
  isImeEnter,
  questionLength,
} from "@/lib/citizen/limits";
import { CITIZEN_COMPOSER } from "@/lib/strings";

type QuestionComposerProps = {
  signedIn: boolean;
  // Scopes the next question from the composer toolbar.
  filter: ReactNode;
  // FR-23a notice under the input; only before the first question.
  showDataNotice: boolean;
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  busy: boolean;
  // Pre-stream send failure (offline, rejected, unknown); shown beside the field.
  error?: string | null;
  textareaRef: RefObject<HTMLTextAreaElement | null>;
};

export function QuestionComposer({
  signedIn,
  filter,
  showDataNotice,
  value,
  onChange,
  onSubmit,
  busy,
  error = null,
  textareaRef,
}: QuestionComposerProps) {
  const length = questionLength(value);
  const showCounter = length >= COUNTER_FROM;
  const describedBy =
    [
      error ? "citizen-question-error" : null,
      "citizen-question-hint",
      showCounter ? "citizen-question-counter" : null,
    ]
      .filter(Boolean)
      .join(" ") || undefined;

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends; Shift+Enter keeps the newline; Ctrl/Cmd+Enter also sends.
    // An Enter that confirms an IME composition (Telex/VNI) is never a send.
    if (!ASK_ENABLED || isImeEnter(event) || event.key !== "Enter") return;
    if (event.shiftKey || event.altKey) return;
    event.preventDefault();
    onSubmit();
  }

  return (
    <div>
      <div className="rounded-2xl border border-border-strong bg-surface px-3 py-2 focus-within:border-primary sm:px-4">
        {error ? (
          <p id="citizen-question-error" role="status" className="py-2 text-body-sm text-foreground">{error}</p>
        ) : null}
        <div className="min-w-0 pt-1">{filter}</div>
        <label htmlFor="citizen-question" className="sr-only">{CITIZEN_COMPOSER.label}</label>
        <textarea
          id="citizen-question"
          ref={textareaRef}
          value={value}
          rows={showDataNotice ? 2 : 1}
          placeholder={CITIZEN_COMPOSER.placeholder}
          aria-describedby={describedBy}
          onChange={(event) => onChange(clampQuestion(event.target.value))}
          onKeyDown={handleKeyDown}
          className="field-sizing-content block max-h-40 min-h-composer-min w-full resize-none rounded-md bg-surface px-2 py-3 text-body text-foreground placeholder:text-subtle-foreground"
        />
        <p id="citizen-question-hint" className="sr-only">{CITIZEN_COMPOSER.hint}</p>
        {showCounter ? (
          <p id="citizen-question-counter" className="text-right text-caption text-muted-foreground">
            {CITIZEN_COMPOSER.counter(length)}
          </p>
        ) : null}
        {ASK_ENABLED ? (
          <div className="flex justify-end">
            <Button
              type="button"
              size="icon"
              aria-label={
                signedIn
                  ? CITIZEN_COMPOSER.sendLabel
                  : CITIZEN_COMPOSER.sendGuestLabel
              }
              aria-disabled={busy ? "true" : undefined}
              className="shrink-0 rounded-full"
              onClick={() => {
                onSubmit();
                textareaRef.current?.focus();
              }}
            >
              <ArrowUp aria-hidden="true" className="size-5" />
            </Button>
          </div>
        ) : null}
      </div>
      {signedIn && showDataNotice ? (
        <p className="mt-2 text-caption text-muted-foreground">{CITIZEN_COMPOSER.dataNotice}</p>
      ) : null}
      {!signedIn ? (
        <p className="mt-2 text-caption text-muted-foreground">{CITIZEN_COMPOSER.guestHint}</p>
      ) : null}
      <p className="mt-1 text-center text-caption text-muted-foreground">{CITIZEN_COMPOSER.disclaimer}</p>
    </div>
  );
}
