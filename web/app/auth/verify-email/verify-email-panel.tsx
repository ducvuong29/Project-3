"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { AlertMessage } from "@/components/auth/alert-message";
import { AuthCard } from "@/components/auth/auth-card";
import { ResendButton } from "@/components/auth/resend-button";
import { Button } from "@/components/ui/button";
import { clearPendingEmail, readPendingEmail } from "@/lib/auth/pending-email";
import { emailRedirectTo } from "@/lib/auth/redirect";
import { ROUTES, VERIFY } from "@/lib/auth/strings";
import { useResendCountdown } from "@/lib/auth/use-resend-countdown";
import { getSupabase } from "@/lib/supabase/client";

const subscribeNothing = () => () => {};
const serverEmail = () => null;

export function VerifyEmailPanel() {
  // Server snapshot is null: until mounted only the H1 and the links render.
  const email = useSyncExternalStore(subscribeNothing, readPendingEmail, serverEmail);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const pendingRef = useRef(false);
  const { start, started, remaining, counting, status } = useResendCountdown();
  const [pending, setPending] = useState(false);
  const [resendFailed, setResendFailed] = useState(false);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  useEffect(() => {
    if (email) start();
  }, [email, start]);

  async function resend() {
    if (!email || !started || remaining > 0 || pendingRef.current) return;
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
    start();
  }

  return (
    <AuthCard>
      <div className="flex flex-col gap-2">
        <h1 ref={headingRef} tabIndex={-1} className="text-display">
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
            inactive={!started || counting}
            pending={pending}
            onClick={resend}
          />
        </div>
      ) : null}
      <p role="status" className="sr-only">
        {email ? status : ""}
      </p>
      <div className="flex flex-col gap-3">
        <Button asChild variant="link" size="sm" className="min-h-touch-target self-start -mx-3">
          <Link href={ROUTES.register} onClick={clearPendingEmail}>
            {VERIFY.changeEmail}
          </Link>
        </Button>
        <Button asChild variant="link" size="sm" className="min-h-touch-target self-start -mx-3">
          <Link href={ROUTES.login}>{VERIFY.toLogin}</Link>
        </Button>
      </div>
    </AuthCard>
  );
}
