import Link from "next/link";
import type { ReactNode } from "react";

import { AuthShowcase } from "@/components/auth/auth-showcase";
import { BrandMark } from "@/components/ui/brand-mark";
import { AUTH_CARD } from "@/lib/auth/strings";
import { CITIZEN_HEADER } from "@/lib/strings";

// Split layout: form column left, illustration right (desktop). The form
// column uses one fixed top offset and width, so the brand and the first line
// of every auth screen sit at the same place and nothing jumps on navigation.
// The brand sits outside <main>: it is chrome, and also the way back to Q&A.
export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      <div className="px-4 py-6 sm:px-8">
        <div className="mx-auto flex w-full max-w-auth-form flex-col gap-8 lg:gap-12">
          <header>
            <Link
              href="/"
              aria-label={AUTH_CARD.returnToQa(CITIZEN_HEADER.brand)}
              className="-ml-2 inline-flex min-h-touch-target items-center gap-2 rounded-control px-2 text-title font-semibold text-foreground"
            >
              <BrandMark className="size-8" />
              {CITIZEN_HEADER.brand}
            </Link>
          </header>
          <main>{children}</main>
        </div>
      </div>
      <AuthShowcase />
    </div>
  );
}
