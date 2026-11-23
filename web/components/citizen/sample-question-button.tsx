"use client";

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
      variant="outline"
      className="h-auto min-h-12 w-full justify-start whitespace-normal px-4 py-3 text-left text-body font-normal"
      onClick={() => onSelect(question)}
    >
      {question}
    </Button>
  );
}
