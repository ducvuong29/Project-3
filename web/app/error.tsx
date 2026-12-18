"use client";

import Link from "next/link";
import { useEffect } from "react";

import { Button, buttonVariants } from "@/components/ui/button";
import { APP_ERROR } from "@/lib/strings";

type ErrorProps = {
  error: unknown;
  // Next 16 recommends `retry` (alternative to `reset` when the error is
  // transient): it re-fetches the segment instead of only clearing state.
  retry: () => void;
};

export default function ErrorBoundary({ error, retry }: ErrorProps) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-reading flex-col items-center justify-center gap-6 px-4 py-16 text-center">
      <div className="flex flex-col gap-3">
        <h1 className="text-display text-balance">{APP_ERROR.title}</h1>
        <p className="text-body text-muted-foreground">{APP_ERROR.body}</p>
      </div>
      <div className="flex flex-wrap items-center justify-center gap-3">
        <Button
          type="button"
          className="min-h-touch-target"
          onClick={() => retry()}
        >
          {APP_ERROR.retry}
        </Button>
        <Link
          href="/"
          className={buttonVariants({
            variant: "outline",
            className: "min-h-touch-target",
          })}
        >
          {APP_ERROR.home}
        </Link>
      </div>
    </main>
  );
}
