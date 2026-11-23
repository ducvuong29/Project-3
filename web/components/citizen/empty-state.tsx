"use client";

import { SampleQuestionButton } from "@/components/citizen/sample-question-button";
import { TrustLegend } from "@/components/citizen/trust-legend";
import { CITIZEN_HOME, SAMPLE_QUESTIONS } from "@/lib/strings";

type EmptyStateProps = {
  forbidden: boolean;
  onSample: (question: string) => void;
};

export function EmptyState({ forbidden, onSample }: EmptyStateProps) {
  return (
    <section className="flex flex-col gap-6">
      <div>
        <h1
          className="text-display text-foreground"
          tabIndex={forbidden ? -1 : undefined}
        >
          {CITIZEN_HOME.heading}
        </h1>
        <p className="mt-2 text-body text-muted-foreground">
          {CITIZEN_HOME.subline}
        </p>
        <p className="mt-2 text-body-sm text-muted-foreground">
          {CITIZEN_HOME.scope}
        </p>
      </div>
      <div>
        <p className="text-overline text-muted-foreground">
          {CITIZEN_HOME.samplesLabel}
        </p>
        <ul className="mt-2 flex flex-col gap-2">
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
