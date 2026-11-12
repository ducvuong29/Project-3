import { Check } from "lucide-react";

export function AnswerStatusLine({ text }: { text: string }) {
  return (
    <p className="flex items-center gap-1.5 text-caption text-muted-foreground">
      <Check
        aria-hidden="true"
        focusable="false"
        className="size-3.5 shrink-0"
      />
      <span>{text}</span>
    </p>
  );
}
