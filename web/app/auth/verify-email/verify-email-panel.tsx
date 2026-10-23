"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

import { AlertMessage } from "@/components/auth/alert-message";
import { AuthCard } from "@/components/auth/auth-card";
import { ResendButton } from "@/components/auth/resend-button";
import { clearPendingEmail, readPendingEmail } from "@/lib/auth/pending-email";
import { emailRedirectTo } from "@/lib/auth/redirect";
import { ROUTES, VERIFY } from "@/lib/auth/strings";
import { getSupabase } from "@/lib/supabase/client";

const COUNTDOWN_MS = 60_000;

const subscribeNothing = () => () => {};
const serverEmail = () => null;

function statusFor(remaining: number): string {
  if (remaining <= 0) return VERIFY.statusReady;
  if (remaining <= 10) return VERIFY.status10;
  if (remaining <= 30) return VERIFY.status30;
  return VERIFY.statusStart;
}

export function VerifyEmailPanel() {
  // Server snapshot is null: until mounted only the H1 and the links render.
  const email = useSyncExternalStore(subscribeNothing, readPendingEmail, serverEmail);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const pendingRef = useRef(false);
  const [deadline, setDeadline] = useState<number | null>(null);
  const [now, setNow] = useState(0);
  const [pending, setPending] = useState(false);
  const [resendFailed, setResendFailed] = useState(false);

  // Deadline-based so throttled background tabs do not drift.
  const startCountdown = useCallback(() => {
    const start = Date.now();
    setNow(start);
    setDeadline(start + COUNTDOWN_MS);
  }, []);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  useEffect(() => {
    if (email) startCountdown();
  }, [email, startCountdown]);

  const remaining = deadline === null ? 0 : Math.max(0, Math.ceil((deadline - now) / 1000));
  const counting = deadline !== null && remaining > 0;

  useEffect(() => {
    if (!counting) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [counting, deadline]);

  async function resend() {
    if (!email || deadline === null || remaining > 0 || pendingRef.current) return;
    pendingRef.current = true;
    setPending(true);
    setResendFailed(false);
    try {
      const { error } = await getSupabase().auth.resend({
        type: "signup",
        email,
        options: { emailRedirectTo: emailRedirectTo() },
      });
      if (error) setResendFailed(true);
    } catch {
      setResendFailed(true);
    }
    pendingRef.current = false;
    setPending(false);
    startCountdown();
  }

  return (
    <AuthCard>
      <div className="flex flex-col gap-2">
        <h1 ref={headingRef} tabIndex={-1} className="text-display outline-none">
          {VERIFY.title}
        </h1>
        {email ? (
          <>
            <p className="text-body text-muted-foreground">{VERIFY.sent(email)}</p>
            <p className="text-body text-muted-foreground">{VERIFY.instruction}</p>
          </>
        ) : null}
      </div>
      {email ? (
        <div className="flex flex-col gap-3">
          {resendFailed ? <AlertMessage message={VERIFY.resendError} /> : null}
          <ResendButton
            label={counting ? VERIFY.resendIn(remaining) : VERIFY.resend}
            inactive={deadline === null || counting}
            pending={pending}
            onClick={resend}
          />
        </div>
      ) : null}
      <p role="status" className="sr-only">
        {email && deadline !== null ? statusFor(remaining) : ""}
      </p>
      <div className="flex flex-col gap-3">
        <Link
          href={ROUTES.register}
          onClick={clearPendingEmail}
          className="text-body-sm text-primary underline-offset-4 hover:underline"
        >
          {VERIFY.changeEmail}
        </Link>
        <Link
          href={ROUTES.login}
          prefetch={false} // 404 until story 1.6
          className="text-body-sm text-primary underline-offset-4 hover:underline"
        >
          {VERIFY.toLogin}
        </Link>
      </div>
    </AuthCard>
  );
}
