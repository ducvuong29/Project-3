"use client";

import type { RefObject } from "react";

import { SampleQuestionButton } from "@/components/citizen/sample-question-button";
import { TrustLegend } from "@/components/citizen/trust-legend";
import { BlurFade } from "@/components/ui/blur-fade";
import { CITIZEN_HOME, SAMPLE_QUESTIONS } from "@/lib/strings";

type EmptyStateProps = {
  // Focus target for the post-login landing (citizen-home.tsx).
  headingRef: RefObject<HTMLHeadingElement | null>;
};

// Left-aligned on the column axis shared with the composer and the samples.
export function EmptyState({ headingRef }: EmptyStateProps) {
  return (
    <section className="flex flex-col gap-3 pb-2 pt-8 md:pt-16">
      <BlurFade>
        <h1
          ref={headingRef}
          tabIndex={-1}
          className="text-hero-sm text-balance text-foreground sm:text-hero"
        >
          {CITIZEN_HOME.heading}
        </h1>
      </BlurFade>
      <BlurFade delay={0.08}>
        <p className="max-w-xl text-body text-muted-foreground">
          {CITIZEN_HOME.subline}
        </p>
      </BlurFade>
    </section>
  );
}

export function QuestionSuggestions({ onSample }: { onSample: (question: string) => void }) {
  return (
    <BlurFade delay={0.24}>
      <section className="flex w-full flex-col gap-6 pb-6">
        <div>
          <p className="text-caption font-medium text-muted-foreground">
            {CITIZEN_HOME.samplesLabel}
          </p>
          <ul className="mt-2 grid gap-3 sm:grid-cols-2">
            {SAMPLE_QUESTIONS.map((question) => (
              <li key={question} className="flex">
                <SampleQuestionButton question={question} onSelect={onSample} />
              </li>
            ))}
          </ul>
        </div>
        <TrustLegend />
      </section>
    </BlurFade>
  );
}
