import type { ReactNode } from "react";

// Content stack of one auth screen. The brand header, the <main> landmark and
// the illustration live in app/auth/layout.tsx so they persist between screens.
export function AuthCard({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-6">{children}</div>;
}
