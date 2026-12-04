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
  // The domain filter: it scopes the next question, so it sits above the input.
  filter: ReactNode;
  // FR-23a notice under the input; only before the first question.
  showDataNotice: boolean;
  value: string;
  onChange: (value: string) => void;
  onGuestIntent: () => void;
  onSubmit: () => void;
  busy: boolean;
  // Pre-stream send failure (offline, rejected, unknown); shown beside the field.
  error?: string | null;
  textareaRef: RefObject<HTMLTextAreaElement | null>;
};

const SEND_BUTTON = "size-composer-min shrink-0 rounded-control";

const GUEST_ENTRY =
  "min-h-composer-min flex-1 justify-start rounded-control border border-border-strong bg-surface px-3 text-left text-body font-normal text-muted-foreground hover:text-foreground";

function SendIcon() {
  return <ArrowUp aria-hidden="true" className="size-5" />;
}

export function QuestionComposer({
  signedIn,
  filter,
  showDataNotice,
  value,
  onChange,
  onGuestIntent,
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
    <div className="sticky bottom-0 z-10 border-t border-border bg-surface xl:bg-background">
      <div
        className={`mx-auto w-full max-w-reading px-4 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] md:px-6 md:pt-3 md:pb-[max(1rem,env(safe-area-inset-bottom))] ${
          signedIn ? "min-[1024px]:px-0" : ""
        }`}
      >
        {signedIn ? (
          <>
            <div className="mb-2">{filter}</div>
            {error ? (
              <p
                id="citizen-question-error"
                role="status"
                className="mb-2 text-body-sm text-foreground"
              >
                {error}
              </p>
            ) : null}
            <div className="flex items-end gap-2">
              {/* The label is for assistive tech only: the placeholder and the
                  send button state the purpose (WCAG 3.3.2 via the name). */}
              <label htmlFor="citizen-question" className="sr-only">
                {CITIZEN_COMPOSER.label}
              </label>
              {/* No maxLength: paste must be NFC-normalized before clamping. */}
              <textarea
                id="citizen-question"
                ref={textareaRef}
                value={value}
                rows={1}
                placeholder={CITIZEN_COMPOSER.placeholder}
                aria-describedby={describedBy}
                onChange={(event) => onChange(clampQuestion(event.target.value))}
                onKeyDown={handleKeyDown}
                className="field-sizing-content max-h-40 min-h-composer-min w-full resize-none rounded-control border border-border-strong bg-surface px-3 py-3 text-body text-foreground placeholder:text-subtle-foreground"
              />
              {ASK_ENABLED ? (
                <Button
                  type="button"
                  size="icon"
                  aria-label={CITIZEN_COMPOSER.sendLabel}
                  aria-disabled={busy ? "true" : undefined}
                  className={SEND_BUTTON}
                  onClick={() => {
                    onSubmit();
                    // The in-flight send must not take focus from the textarea.
                    textareaRef.current?.focus();
                  }}
                >
                  <SendIcon />
                </Button>
              ) : null}
            </div>
            <p id="citizen-question-hint" className="sr-only">
              {CITIZEN_COMPOSER.hint}
            </p>
            {showCounter ? (
              <p
                id="citizen-question-counter"
                className="mt-1 text-right text-caption text-muted-foreground"
              >
                {CITIZEN_COMPOSER.counter(length)}
              </p>
            ) : null}
            {showDataNotice ? (
              <p className="mt-2 text-caption text-muted-foreground">
                {CITIZEN_COMPOSER.dataNotice}
              </p>
            ) : null}
            <p className="mt-1 text-caption text-muted-foreground">
              {CITIZEN_COMPOSER.disclaimer}
            </p>
          </>
        ) : (
          <>
            <div className="mb-2">{filter}</div>
            <div className="flex items-stretch gap-2">
              <Button
                type="button"
                variant="outline"
                className={GUEST_ENTRY}
                onClick={onGuestIntent}
              >
                {CITIZEN_COMPOSER.guestEntry}
              </Button>
              <Button
                type="button"
                size="icon"
                aria-label={CITIZEN_COMPOSER.sendLabel}
                className={SEND_BUTTON}
                onClick={onGuestIntent}
              >
                <SendIcon />
              </Button>
            </div>
            <p className="mt-2 text-caption text-muted-foreground">
              {CITIZEN_COMPOSER.disclaimer}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
