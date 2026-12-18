"use client";

import { ArrowUpRight } from "lucide-react";

import { Button } from "@/components/ui/button";

type SampleQuestionButtonProps = {
  question: string;
  onSelect: (question: string) => void;
};

// A card that lifts on hover (transform only; the lift is off under reduced
// motion). Press fills the composer; nothing is sent.
export function SampleQuestionButton({
  question,
  onSelect,
}: SampleQuestionButtonProps) {
  return (
    <Button
      type="button"
      variant="outline"
      className="group h-auto min-h-touch-target w-full items-start justify-between gap-3 rounded-xl border-border bg-surface px-4 py-3 text-left text-body-sm font-normal whitespace-normal transition-[transform,border-color] duration-fast hover:-translate-y-0.5 hover:border-primary motion-reduce:hover:translate-y-0"
      onClick={() => onSelect(question)}
    >
      {question}
      <ArrowUpRight aria-hidden="true" className="mt-0.5 shrink-0 text-subtle-foreground group-hover:text-primary" />
    </Button>
  );
}
