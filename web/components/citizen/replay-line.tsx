import { Button } from "@/components/ui/button";
import { isStaleAnswer } from "@/lib/citizen/history";
import type { AnswerReplay } from "@/lib/citizen/use-ask";
import { formatDateICT } from "@/lib/format";
import { CITIZEN_HISTORY, formatDataDate } from "@/lib/strings";

export type ReaskBinding = {
  // The current corpus build date (the header's data date); null until known.
  currentCorpusAsOf: string | null;
  onReask: (question: string) => void;
};

// Above an answer loaded from history: when it was given and how current its
// data was, never today's date. The re-ask action appears only when the corpus
// has moved on since; it starts a new turn and keeps the old answer.
export function ReplayLine({
  replay,
  reask,
}: {
  replay: AnswerReplay;
  reask: ReaskBinding;
}) {
  const stale = isStaleAnswer(replay.corpusAsOf, reask.currentCorpusAsOf);
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <p className="text-caption text-muted-foreground">
        {CITIZEN_HISTORY.replayLine(
          formatDateICT(replay.answeredAt),
          replay.corpusAsOf ? formatDataDate(replay.corpusAsOf) : "",
        )}
      </p>
      {stale ? (
        <Button
          type="button"
          variant="outline"
          className="min-h-touch-target"
          onClick={() => reask.onReask(replay.question)}
        >
          {CITIZEN_HISTORY.reask}
        </Button>
      ) : null}
    </div>
  );
}
