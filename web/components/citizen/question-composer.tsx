"use client";

import { ArrowUp } from "lucide-react";
import type { KeyboardEvent, RefObject } from "react";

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
  value: string;
  onChange: (value: string) => void;
  onGuestIntent: () => void;
  onSubmit: () => void;
  busy: boolean;
  textareaRef: RefObject<HTMLTextAreaElement | null>;
};

const SEND_BUTTON =
  "flex size-11 min-h-composer-min min-w-touch-target items-center justify-center rounded-xl bg-primary text-primary-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50";

const GUEST_ENTRY =
  "min-h-composer-min flex-1 rounded-xl border border-border-strong bg-surface px-3 text-left text-body text-muted-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50";

function SendIcon() {
  return <ArrowUp aria-hidden="true" className="size-5" />;
}

export function QuestionComposer({
  signedIn,
  value,
  onChange,
  onGuestIntent,
  onSubmit,
  busy,
  textareaRef,
}: QuestionComposerProps) {
  const length = questionLength(value);
  const showCounter = length >= COUNTER_FROM;

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Ctrl/Cmd+Enter is the reserved send gesture. IME-confirming Enters are
    // never a submit; plain Enter keeps its newline.
    if (
      ASK_ENABLED &&
      !isImeEnter(event) &&
      event.key === "Enter" &&
      (event.metaKey || event.ctrlKey)
    ) {
      event.preventDefault();
      onSubmit();
    }
  }

  return (
    <div className="sticky bottom-0 z-10 border-t border-border bg-surface">
      <div className="mx-auto w-full max-w-reading px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]">
        {signedIn ? (
          <>
            <p className="text-caption text-muted-foreground">
              {CITIZEN_COMPOSER.dataNotice}
            </p>
            <label
              htmlFor="citizen-question"
              className="mt-2 block text-label text-foreground"
            >
              {CITIZEN_COMPOSER.label}
            </label>
            <div className="mt-1 flex items-end gap-2">
              {/* No maxLength: paste must be NFC-normalized before clamping. */}
              <textarea
                id="citizen-question"
                ref={textareaRef}
                value={value}
                placeholder={CITIZEN_COMPOSER.placeholder}
                aria-describedby={
                  showCounter ? "citizen-question-counter" : undefined
                }
                onChange={(event) => onChange(clampQuestion(event.target.value))}
                onKeyDown={handleKeyDown}
                className="min-h-composer-min w-full resize-y rounded-xl border border-border-strong bg-surface px-3 py-2 text-body text-foreground outline-none placeholder:text-subtle-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50"
              />
              {ASK_ENABLED ? (
                <button
                  type="button"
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
                </button>
              ) : null}
            </div>
            {showCounter ? (
              <p
                id="citizen-question-counter"
                className="mt-1 text-right text-caption text-muted-foreground"
              >
                {CITIZEN_COMPOSER.counter(length)}
              </p>
            ) : null}
            <p className="mt-2 text-caption text-muted-foreground">
              {CITIZEN_COMPOSER.disclaimer}
            </p>
          </>
        ) : (
          <>
            <div className="flex items-stretch gap-2">
              <button
                type="button"
                className={GUEST_ENTRY}
                onClick={onGuestIntent}
              >
                {CITIZEN_COMPOSER.guestEntry}
              </button>
              <button
                type="button"
                aria-label={CITIZEN_COMPOSER.sendLabel}
                className={SEND_BUTTON}
                onClick={onGuestIntent}
              >
                <SendIcon />
              </button>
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
