import type { Metadata } from "next";
import Link from "next/link";

import { BrandMark } from "@/components/ui/brand-mark";
import { buttonVariants } from "@/components/ui/button";
import { APP_NOT_FOUND, CITIZEN_HEADER } from "@/lib/strings";

export const metadata: Metadata = {
  title: `${APP_NOT_FOUND.title} · ${CITIZEN_HEADER.brand}`,
};

// Root not-found handles every unmatched URL. Server component: no hooks.
export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-reading flex-col items-center justify-center gap-6 px-4 py-16 text-center">
      <Link
        href="/"
        className="inline-flex min-h-touch-target items-center gap-2 rounded-control text-title font-semibold text-foreground"
      >
        <BrandMark className="size-8" />
        {CITIZEN_HEADER.brand}
      </Link>
      <div className="flex flex-col gap-3">
        <h1 className="text-display text-balance">{APP_NOT_FOUND.title}</h1>
        <p className="text-body text-muted-foreground">{APP_NOT_FOUND.body}</p>
      </div>
      <Link
        href="/"
        className={buttonVariants({ className: "min-h-touch-target" })}
      >
        {APP_NOT_FOUND.action}
      </Link>
    </main>
  );
}
