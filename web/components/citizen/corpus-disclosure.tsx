import { ChevronDown } from "lucide-react";

import { ANSWER_CARD } from "@/lib/strings";

export function CorpusDisclosure({ documents }: { documents: string[] }) {
  return (
    <details className="group border-t border-border pt-1">
      <summary className="flex min-h-touch-target cursor-pointer items-center gap-2 text-label text-muted-foreground">
        <ChevronDown
          aria-hidden="true"
          focusable="false"
          className="size-4 transition-transform duration-150 group-open:rotate-180 motion-reduce:transition-none"
        />
        {ANSWER_CARD.corpusSummary}
      </summary>
      <ul className="list-disc py-2 pl-[18px] text-body-sm break-words text-foreground">
        {documents.map((name, index) => (
          <li key={index}>{name}</li>
        ))}
      </ul>
    </details>
  );
}
