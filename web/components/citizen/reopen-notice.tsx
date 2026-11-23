import Link from "next/link";

import { Button, buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ReopenState } from "@/lib/citizen/use-reopen";
import { ROUTES } from "@/lib/auth/strings";
import { CITIZEN_HISTORY } from "@/lib/strings";

type ReopenNoticeProps = {
  state: ReopenState;
  onRetry: () => void;
  onNew: () => void;
};

// Stands in for the thread while a stored conversation opens, and when it
// cannot open. Neutral like a failure turn: nothing here is a legal answer.
export function ReopenNotice({ state, onRetry, onNew }: ReopenNoticeProps) {
  if (state.status === "loading") {
    return (
      <div role="status" aria-busy="true" className="flex flex-col gap-4">
        <span className="sr-only">{CITIZEN_HISTORY.loading}</span>
        <Skeleton className="ml-auto h-10 w-2/3 rounded-2xl" />
        <Skeleton className="h-40 w-full rounded-2xl" />
      </div>
    );
  }
  if (state.status !== "notfound" && state.status !== "error") return null;
  const gone = state.status === "notfound";
  return (
    <div
      role="alert"
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface-muted px-4 py-3"
    >
      <h2 className="text-body-sm font-semibold text-foreground">
        {gone ? CITIZEN_HISTORY.notFoundTitle : CITIZEN_HISTORY.errorTitle}
      </h2>
      <p className="text-body-sm text-muted-foreground">
        {gone ? CITIZEN_HISTORY.notFound : CITIZEN_HISTORY.error}
      </p>
      <div className="flex flex-wrap gap-2">
        {gone ? null : (
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target"
            onClick={onRetry}
          >
            {CITIZEN_HISTORY.retry}
          </Button>
        )}
        <Button
          type="button"
          variant={gone ? "default" : "ghost"}
          className="min-h-touch-target"
          onClick={onNew}
        >
          {CITIZEN_HISTORY.newConversation}
        </Button>
        {gone ? (
          <Link
            href={ROUTES.account}
            className={buttonVariants({
              variant: "ghost",
              className: "min-h-touch-target",
            })}
          >
            {CITIZEN_HISTORY.openAccount}
          </Link>
        ) : null}
      </div>
    </div>
  );
}
