"use client";

import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { AlertMessage } from "@/components/auth/alert-message";
import { AuthCard } from "@/components/auth/auth-card";
import { FormField } from "@/components/auth/form-field";
import { Button } from "@/components/ui/button";
import { emailRedirectTo } from "@/lib/auth/redirect";
import { FORGOT, ROUTES, VERIFY } from "@/lib/auth/strings";
import { useResendCountdown } from "@/lib/auth/use-resend-countdown";
import { normalizeEmail, validateForgot } from "@/lib/auth/validate";
import { getSupabase } from "@/lib/supabase/client";

export function ForgotPasswordForm() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | undefined>();
  const [sent, setSent] = useState(false);
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState(false);
  const countdown = useResendCountdown();
  const pendingRef = useRef(false);
  const alertRef = useRef<HTMLDivElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const sentRef = useRef<HTMLParagraphElement>(null);

  // The only field takes focus on first paint.
  useEffect(() => {
    emailRef.current?.focus();
  }, []);

  useEffect(() => {
    if (failed) alertRef.current?.focus();
  }, [failed]);

  // "Sent" is a status, not a page: focus its text so a screen reader hears the
  // outcome even without a live-region announcement.
  useEffect(() => {
    if (sent) sentRef.current?.focus();
  }, [sent]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current || countdown.counting) return;
    setFailed(false);

    const issue = validateForgot({ email });
    setError(issue ?? undefined);
    if (issue) {
      emailRef.current?.focus();
      return;
    }

    pendingRef.current = true;
    setPending(true);
    // Every HTTP response (success, 4xx, 5xx) looks the same: Supabase only
    // rate-limits and mails real users, so any distinct outcome leaks existence.
    // Only "no response at all" is reported.
    let reached = true;
    try {
      const { error: authError } = await getSupabase().auth.resetPasswordForEmail(
        normalizeEmail(email),
        { redirectTo: emailRedirectTo() },
      );
      if (authError && isAuthRetryableFetchError(authError) && authError.status === 0) {
        reached = false;
      }
    } catch {
      reached = false;
    }
    pendingRef.current = false;
    setPending(false);
    if (reached) {
      setSent(true);
      countdown.start();
    } else {
      setSent(false);
      setFailed(true);
    }
  }

  return (
    <AuthCard>
      <div className="flex flex-col gap-2">
        <h1 className="text-display">{FORGOT.title}</h1>
        <p className="text-body text-muted-foreground">{FORGOT.subline}</p>
      </div>
      <div role="status" className="text-body text-muted-foreground">
        {sent ? (
          <p ref={sentRef} tabIndex={-1}>
            {FORGOT.sent}
          </p>
        ) : null}
        <p className="sr-only">{countdown.status}</p>
      </div>
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
        {failed ? <AlertMessage ref={alertRef} message={FORGOT.network} /> : null}
        <FormField
          id="email"
          label={FORGOT.email}
          ref={emailRef}
          type="email"
          inputMode="email"
          autoComplete="email"
          autoCapitalize="none"
          spellCheck={false}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={error}
        />
        <Button
          type="submit"
          className="mt-2 w-full min-h-12"
          aria-disabled={pending || countdown.counting ? "true" : undefined}
        >
          {pending ? <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : null}
          {countdown.counting ? VERIFY.resendIn(countdown.remaining) : FORGOT.submit}
        </Button>
      </form>
      <Button asChild variant="link" size="sm" className="min-h-touch-target self-start -mx-3">
        <Link href={ROUTES.login}>{FORGOT.toLogin}</Link>
      </Button>
    </AuthCard>
  );
}
