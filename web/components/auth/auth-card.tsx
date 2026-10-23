import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";

export function AuthCard({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-dvh items-center justify-center p-4">
      <Card className="w-full max-w-[420px] rounded-2xl border border-border bg-surface p-6">
        {children}
      </Card>
    </main>
  );
}
