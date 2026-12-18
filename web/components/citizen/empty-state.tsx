"use client";

import type { RefObject } from "react";

import { BrandMark } from "@/components/ui/brand-mark";
import { SampleQuestionButton } from "@/components/citizen/sample-question-button";
import { TrustLegend } from "@/components/citizen/trust-legend";
import { CITIZEN_HOME, SAMPLE_QUESTIONS } from "@/lib/strings";

type EmptyStateProps = {
  // Focus target for the post-login landing (citizen-home.tsx).
  headingRef: RefObject<HTMLHeadingElement | null>;
};

export function EmptyState({ headingRef }: EmptyStateProps) {
  return (
    <section className="flex flex-col items-center gap-5 pb-2 pt-8 text-center md:pt-16">
      <BrandMark className="size-14" />
      <div>
        <h1
          ref={headingRef}
          tabIndex={-1}
          className="text-hero-sm text-balance text-foreground sm:text-hero"
        >
          {CITIZEN_HOME.heading}
        </h1>
        <p className="mx-auto mt-3 max-w-lg text-body-sm text-muted-foreground">
          {CITIZEN_HOME.subline}
        </p>
      </div>
    </section>
  );
}

export function QuestionSuggestions({ onSample }: { onSample: (question: string) => void }) {
  return (
    <section className="mx-auto flex w-full max-w-xl flex-col gap-3 px-1 pb-6 sm:px-4">
      <div>
        <p className="mt-2 text-caption font-medium text-muted-foreground">
          {CITIZEN_HOME.samplesLabel}
        </p>
        <p className="mt-1 text-caption text-muted-foreground">
          {CITIZEN_HOME.samplesHint}
        </p>
        <ul className="mt-1 divide-y divide-border">
          {SAMPLE_QUESTIONS.map((question) => (
            <li key={question}>
              <SampleQuestionButton question={question} onSelect={onSample} />
            </li>
          ))}
        </ul>
      </div>
      <TrustLegend />
    </section>
  );
}
