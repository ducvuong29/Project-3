"use client";

import { ArrowUpRight } from "lucide-react";

import { Button } from "@/components/ui/button";

type SampleQuestionButtonProps = {
  question: string;
  onSelect: (question: string) => void;
};

export function SampleQuestionButton({
  question,
  onSelect,
}: SampleQuestionButtonProps) {
  return (
    <Button
      type="button"
      variant="ghost"
      className="group h-auto min-h-touch-target w-full justify-between gap-4 rounded-md px-1 py-2 text-left text-body-sm font-normal whitespace-normal"
      onClick={() => onSelect(question)}
    >
      {question}
      <ArrowUpRight aria-hidden="true" className="shrink-0 text-subtle-foreground group-hover:text-primary" />
    </Button>
  );
}
