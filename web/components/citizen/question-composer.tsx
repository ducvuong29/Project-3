"use client";

import { ArrowUp } from "lucide-react";
import { useState, type KeyboardEvent, type ReactNode, type RefObject } from "react";

import { BlurFade } from "@/components/ui/blur-fade";
import { BorderBeam } from "@/components/ui/border-beam";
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
  // Scopes the next question; sits in the composer footer, left of send.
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
  const [focused, setFocused] = useState(false);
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
    <BlurFade delay={0.16}>
      <div
        className="relative rounded-2xl border border-border-strong bg-surface px-3 py-2 transition-colors focus-within:border-primary sm:px-4"
        onFocus={() => setFocused(true)}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false);
        }}
      >
        {focused ? <BorderBeam size={96} duration={6} borderWidth={2} /> : null}
        {error ? (
          <p id="citizen-question-error" role="status" className="py-2 text-body-sm text-foreground">{error}</p>
        ) : null}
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
        <div className="flex items-center justify-between gap-2 pt-1">
          <div className="min-w-0">{filter}</div>
          {ASK_ENABLED ? (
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
          ) : null}
        </div>
      </div>
      <div className="mt-2 flex flex-col gap-1 px-1 text-caption text-muted-foreground">
        {signedIn && showDataNotice ? <p>{CITIZEN_COMPOSER.dataNotice}</p> : null}
        {!signedIn ? <p>{CITIZEN_COMPOSER.guestHint}</p> : null}
        <p>{CITIZEN_COMPOSER.disclaimer}</p>
      </div>
    </BlurFade>
  );
}
