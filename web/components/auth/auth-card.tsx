import { BrandMark } from "@/components/ui/brand-mark";
import Link from "next/link";
import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { AUTH_CARD } from "@/lib/auth/strings";
import { CITIZEN_HEADER } from "@/lib/strings";

// Small brand mark above the card; it is also the way back to the Q&A page.
// It sits outside <main>: it is chrome, not a text link inside the content.
export function AuthCard({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-6 p-4">
      <header>
        <Link
          href="/"
          aria-label={AUTH_CARD.returnToQa(CITIZEN_HEADER.brand)}
          className="inline-flex min-h-touch-target items-center gap-2 rounded-control text-title font-semibold text-foreground"
        >
          <BrandMark className="size-8" />
          {CITIZEN_HEADER.brand}
        </Link>
      </header>
      <main className="flex w-full justify-center">
        <Card className="w-full max-w-[420px] rounded-2xl border border-border bg-surface p-6 sm:p-8">{children}</Card>
      </main>
    </div>
  );
}
