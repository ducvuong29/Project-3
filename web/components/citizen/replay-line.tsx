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

// In the answer card's footer, for an answer loaded from history: when it was
// given and how current its data was, never today's date.
export function ReplayDate({ replay }: { replay: AnswerReplay }) {
  return (
    <p>
      {CITIZEN_HISTORY.replayLine(
        formatDateICT(replay.answeredAt),
        replay.corpusAsOf ? formatDataDate(replay.corpusAsOf) : "",
      )}
    </p>
  );
}

// Shown only when the corpus has moved on since the answer; it starts a new
// turn and keeps the old answer. While another ask is in flight the thread's
// handler announces CITIZEN_ASK.busy instead of starting a turn.
export function ReaskButton({
  replay,
  reask,
}: {
  replay: AnswerReplay;
  reask: ReaskBinding;
}) {
  if (!isStaleAnswer(replay.corpusAsOf, reask.currentCorpusAsOf)) return null;
  return (
    <Button
      type="button"
      variant="outline"
      className="min-h-touch-target min-w-touch-target shrink-0"
      onClick={() => reask.onReask(replay.question)}
    >
      {CITIZEN_HISTORY.reask}
    </Button>
  );
}
