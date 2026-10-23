"use client";

import { useCallback, useEffect, useState } from "react";

import { VERIFY } from "@/lib/auth/strings";

const COUNTDOWN_MS = 60_000;

function statusFor(remaining: number): string {
  if (remaining <= 0) return VERIFY.statusReady;
  if (remaining <= 10) return VERIFY.status10;
  if (remaining <= 30) return VERIFY.status30;
  return VERIFY.statusStart;
}

// 60 s resend countdown, deadline-based so throttled background tabs do not
// drift. `status` only changes at the 60 s / 30 s / 10 s / 0 milestones.
export function useResendCountdown() {
  const [deadline, setDeadline] = useState<number | null>(null);
  const [now, setNow] = useState(0);

  const start = useCallback(() => {
    const begin = Date.now();
    setNow(begin);
    setDeadline(begin + COUNTDOWN_MS);
  }, []);

  const started = deadline !== null;
  const remaining = started ? Math.max(0, Math.ceil((deadline - now) / 1000)) : 0;
  const counting = started && remaining > 0;

  useEffect(() => {
    if (!counting) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [counting, deadline]);

  return { start, started, remaining, counting, status: started ? statusFor(remaining) : "" };
}
