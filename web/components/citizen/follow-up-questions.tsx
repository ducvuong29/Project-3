"use client";

import { ArrowUpRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ANSWER_CARD } from "@/lib/strings";

type FollowUpQuestionsProps = {
  questions: string[];
  // Sends the chosen question as the next turn of this conversation.
  onAsk: (question: string) => void;
};

// Up to three next questions the model proposed from the answer's own documents
// (abstain prompt v2). A press sends it; there is no extra heading, the group
// name is for screen readers.
export function FollowUpQuestions({ questions, onAsk }: FollowUpQuestionsProps) {
  if (questions.length === 0) return null;
  return (
    <div
      role="group"
      aria-label={ANSWER_CARD.followUpsLabel}
      className="flex flex-col items-start gap-2"
    >
      {questions.map((question) => (
        <Button
          key={question}
          type="button"
          variant="outline"
          className="group h-auto min-h-touch-target max-w-full justify-between gap-3 rounded-xl bg-surface px-4 py-2 text-left text-body-sm font-normal whitespace-normal"
          onClick={() => onAsk(question)}
        >
          {question}
          <ArrowUpRight
            aria-hidden="true"
            className="shrink-0 text-subtle-foreground group-hover:text-primary"
          />
        </Button>
      ))}
    </div>
  );
}
