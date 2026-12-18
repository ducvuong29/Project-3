import { Check, Circle, Clock, LoaderCircle } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";

import { Skeleton } from "@/components/ui/skeleton";
import type { RetrievedArticle } from "@/lib/api-types";
import { CITIZEN_ASK } from "@/lib/strings";

type StepProgressProps = {
  phase: 0 | 1;
  retrieved: RetrievedArticle[];
};

type StepState = "active" | "done" | "pending";

const TEXT_CLASS: Record<StepState, string> = {
  active: "text-body-sm font-semibold text-primary",
  done: "text-body-sm text-foreground",
  pending: "text-body-sm text-muted-foreground",
};

function StepIcon({ state }: { state: StepState }) {
  if (state === "active") {
    return (
      <>
        <LoaderCircle
          aria-hidden="true"
          className="size-4 animate-spin motion-reduce:hidden"
        />
        <Clock
          aria-hidden="true"
          className="hidden size-4 text-muted-foreground motion-reduce:block"
        />
      </>
    );
  }
  if (state === "done") {
    return <Check aria-hidden="true" className="size-4 text-ok" />;
  }
  return <Circle aria-hidden="true" className="size-4 text-muted-foreground" />;
}

// The waiting state of surface A. One polite channel announces the current
// phase; the terminal status is announced by the persistent AskAnnouncer, so
// the wait block never repeats it. Retrieved chips and the neutral skeleton
// announce nothing.
export function StepProgress({ phase, retrieved }: StepProgressProps) {
  const reduced = useReducedMotion() === true;
  const steps: { label: string; state: StepState }[] = [
    {
      label: CITIZEN_ASK.phases.research,
      state: phase === 0 ? "active" : "done",
    },
    {
      label: CITIZEN_ASK.phases.check,
      state: phase === 1 ? "active" : "pending",
    },
  ];

  return (
    <div
      data-slot="step-progress"
      className="rounded-lg border border-border bg-surface px-4 py-3"
    >
      <p role="status" aria-live="polite" className="sr-only">
        {steps[phase].label}
      </p>
      <ol aria-live="off" className="flex flex-col gap-2">
        {steps.map((step) => (
          <li
            key={step.label}
            data-state={step.state}
            aria-current={step.state === "active" ? "step" : undefined}
            className="flex items-center gap-2"
          >
            <StepIcon state={step.state} />
            {step.state === "active" && !reduced ? (
              <motion.span
                className={TEXT_CLASS[step.state]}
                animate={{ opacity: [1, 0.55, 1] }}
                transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
              >
                {step.label}
              </motion.span>
            ) : (
              <span className={TEXT_CLASS[step.state]}>{step.label}</span>
            )}
          </li>
        ))}
      </ol>
      {retrieved.length > 0 ? (
        <div aria-live="off" className="mt-3">
          <p className="text-caption text-muted-foreground">
            {CITIZEN_ASK.retrievedHeading}
          </p>
          <ul className="mt-1 flex flex-wrap gap-2">
            {retrieved.map((article) => (
              <li
                key={article.chunk_id}
                className="rounded-sm bg-primary-tint px-2 py-1 text-caption font-semibold text-primary"
              >
                {article.title}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div aria-hidden="true" className="mt-3 flex flex-col gap-2">
        <Skeleton className="h-3 w-2/3" />
        <Skeleton className="h-3 w-1/2" />
      </div>
    </div>
  );
}
