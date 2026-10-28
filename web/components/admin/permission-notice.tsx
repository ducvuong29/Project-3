"use client";

import { CircleAlert } from "lucide-react";
import { useEffect } from "react";

import { ADMIN_PAGES } from "@/lib/strings";

// Rendered on the home page for an authenticated role `user`; the page gives
// its h1 tabIndex={-1} so this notice can move focus there.
export function PermissionNotice() {
  useEffect(() => {
    document.querySelector<HTMLElement>("main h1")?.focus();
  }, []);

  return (
    <div
      role="alert"
      className="flex w-full items-start gap-2 rounded-xl border border-destructive/30 bg-destructive-tint p-3 text-left text-body-sm text-destructive"
    >
      <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span>{ADMIN_PAGES.forbidden}</span>
    </div>
  );
}
