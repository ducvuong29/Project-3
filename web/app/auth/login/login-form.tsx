"use client";

import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { AlertMessage } from "@/components/auth/alert-message";
import { AuthCard } from "@/components/auth/auth-card";
import { DraftPreview } from "@/components/auth/draft-preview";
import { FormField } from "@/components/auth/form-field";
import { PasswordToggle } from "@/components/auth/password-toggle";
import { ResendButton } from "@/components/auth/resend-button";
import { Button } from "@/components/ui/button";
import { clearDraft, readDraft, type Draft } from "@/lib/auth/draft";
import { markLandingFocus } from "@/lib/auth/focus";
import { landingFor, roleFromClaims } from "@/lib/auth/landing";
import { clearPendingEmail } from "@/lib/auth/pending-email";
import { emailRedirectTo } from "@/lib/auth/redirect";
import {
  DRAFT_PREVIEW,
  LOGIN,
  LOGIN_ALERTS,
  REGISTER_ERRORS,
  RESET_LINK,
  ROUTES,
  VERIFY,
} from "@/lib/auth/strings";
import { useResendCountdown } from "@/lib/auth/use-resend-countdown";
import { isValidEmail, normalizeEmail, validateLogin, type LoginField } from "@/lib/auth/validate";
import { getSupabase } from "@/lib/supabase/client";

type Alert = keyof typeof LOGIN_ALERTS;
type Session = "unknown" | "none" | "present";

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  // Read once: the arrival effect must not re-run when the URL changes.
  const arrivalRef = useRef({
    notices: params.getAll("notice"),
    error: params.get("error"),
    reason: params.get("reason"),
    next: params.get("next"),
  });

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [errors, setErrors] = useState<Partial<Record<LoginField, string>>>({});
  const [alert, setAlert] = useState<Alert | null>(null);
  const [session, setSession] = useState<Session>("unknown");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [draftDiscarded, setDraftDiscarded] = useState(false);
  const [pending, setPending] = useState(false);
  const [resendPending, setResendPending] = useState(false);
  const [resendFailed, setResendFailed] = useState(false);
  const countdown = useResendCountdown();

  const pendingRef = useRef(false);
  const resendPendingRef = useRef(false);
  const navigatedRef = useRef(false);
  const alertRef = useRef<HTMLDivElement>(null);
  const resendRef = useRef<HTMLButtonElement>(null);
  const resetLinkRef = useRef<HTMLAnchorElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const fieldRefs = { email: emailRef, password: passwordRef };

  // At most one replace(), whether from the arrival or a login.
  function go(href: string) {
    if (navigatedRef.current) return;
    navigatedRef.current = true;
    router.replace(href);
  }

  useEffect(() => {
    let cancelled = false;
    const { notices, error, reason, next } = arrivalRef.current;
    async function arrive() {
      let claims: unknown = null;
      try {
        const { data } = await getSupabase().auth.getClaims();
        claims = data?.claims ?? null;
      } catch {
        // Missing env or a network failure: treat as signed out.
      }
      if (cancelled) return;
      const held = readDraft();
      if (claims) {
        // A session is already present: land immediately and let the
        // destination take focus.
        setSession("present");
        markLandingFocus();
        go(landingFor(roleFromClaims(claims), held, next));
        return;
      }
      setSession("none");
      setDraft(held);
      if (reason === "expired") setAlert("expired");
      else if (error === "confirm_link") setAlert("confirmLink");
      else if (error === "reset_link") setAlert("resetLink");
    }
    void arrive();
    return () => {
      cancelled = true;
    };
    // Once after mount: `go` only touches refs and the router.
  }, []);

  // Signed out: the email field is the first thing to fill; an arrival alert
  // owns focus instead (its own effect runs after this one).
  useEffect(() => {
    if (session === "none" && !alert) emailRef.current?.focus();
  }, [session, alert]);

  useEffect(() => {
    if (alert === "unconfirmed" || alert === "confirmLink") resendRef.current?.focus();
    else if (alert === "resetLink") resetLinkRef.current?.focus();
    else if (alert === "credentials") emailRef.current?.focus();
    else if (alert) alertRef.current?.focus();
  }, [alert]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current) return;
    setAlert(null);
    setResendFailed(false);

    const issues = validateLogin({ email, password });
    setErrors(Object.fromEntries(issues.map((issue) => [issue.field, issue.message])));
    if (issues.length > 0) {
      fieldRefs[issues[0].field].current?.focus();
      return;
    }

    pendingRef.current = true;
    setPending(true);
    try {
      const supabase = getSupabase();
      const { error } = await supabase.auth.signInWithPassword({
        email: normalizeEmail(email),
        password,
      });
      if (!error) {
        clearPendingEmail();
        let claims: unknown = null;
        try {
          claims = (await supabase.auth.getClaims()).data?.claims ?? null;
        } catch {
          // No readable claims: the role defaults to user.
        }
        markLandingFocus();
        go(landingFor(roleFromClaims(claims), readDraft(), arrivalRef.current.next));
        return; // stay pending while navigating
      }
      if (error.code === "email_not_confirmed") setAlert("unconfirmed");
      else if (error.status === 429) setAlert("rateLimit");
      else if (isAuthRetryableFetchError(error)) setAlert("network");
      else setAlert("credentials");
    } catch {
      setAlert("network");
    }
    pendingRef.current = false;
    setPending(false);
  }

  async function resend() {
    if (resendPendingRef.current || countdown.counting) return;
    if (!isValidEmail(email)) {
      setErrors({ email: REGISTER_ERRORS.email });
      emailRef.current?.focus();
      return;
    }
    setErrors({});
    resendPendingRef.current = true;
    setResendPending(true);
    setResendFailed(false);
    try {
      const { error } = await getSupabase().auth.resend({
        type: "signup",
        email: normalizeEmail(email),
        options: { emailRedirectTo: emailRedirectTo() },
      });
      if (error) setResendFailed(true);
    } catch {
      setResendFailed(true);
    }
    resendPendingRef.current = false;
    setResendPending(false);
    countdown.start();
  }

  function discardDraft() {
    clearDraft();
    setDraft(null);
    setDraftDiscarded(true);
    // The discard control disappears with the preview; stay on the first field.
    emailRef.current?.focus();
  }

  if (session === "unknown") {
    return (
      <AuthCard>
        <h1 className="text-display">{LOGIN.title}</h1>
      </AuthCard>
    );
  }

  const { notices, error: linkError, reason } = arrivalRef.current;
  // Any arrival alert suppresses both notices; password_reset beats confirmed.
  const arrivalAlert =
    reason === "expired" || linkError === "confirm_link" || linkError === "reset_link";
  const resetNotice = notices.includes("password_reset");
  const showPasswordReset = session === "none" && resetNotice && !arrivalAlert;
  const showConfirmed =
    notices.includes("confirmed") &&
    (session === "present" || (!arrivalAlert && !resetNotice));
  const showStatus = showPasswordReset || showConfirmed || draftDiscarded;
  const canResend = alert === "unconfirmed" || alert === "confirmLink";

  return (
    <AuthCard>
      <h1 tabIndex={-1} className="text-display">
        {LOGIN.title}
      </h1>
      <div
        role="status"
        className={
          showStatus
            ? "flex flex-col gap-1 text-body text-muted-foreground"
            : "sr-only"
        }
      >
        {showPasswordReset ? <p>{LOGIN.passwordReset}</p> : null}
        {showConfirmed ? <p>{LOGIN.confirmed}</p> : null}
        {draftDiscarded ? <p>{DRAFT_PREVIEW.discarded}</p> : null}
        {canResend ? <p className="sr-only">{countdown.status}</p> : null}
      </div>
      {draft && draft.question.trim() ? (
        <DraftPreview draft={draft} onDiscard={discardDraft} />
      ) : null}
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
        {alert === "resetLink" ? (
          <AlertMessage
            ref={alertRef}
            message={LOGIN_ALERTS.resetLink}
            action={
              <Button
                asChild
                variant="link"
                size="sm"
                className="min-h-touch-target -mx-3 text-foreground"
              >
                <Link ref={resetLinkRef} href={ROUTES.forgotPassword}>
                  {RESET_LINK.action}
                </Link>
              </Button>
            }
          />
        ) : alert === "rateLimit" ? (
          <AlertMessage
            ref={alertRef}
            message={LOGIN_ALERTS.rateLimit}
            action={
              <Button
                asChild
                variant="link"
                size="sm"
                className="min-h-touch-target -mx-3 text-foreground"
              >
                <Link href={ROUTES.forgotPassword}>{LOGIN.forgotPassword}</Link>
              </Button>
            }
          />
        ) : alert ? (
          <AlertMessage ref={alertRef} message={LOGIN_ALERTS[alert]} />
        ) : null}
        {canResend ? (
          <>
            <ResendButton
              ref={resendRef}
              label={countdown.counting ? VERIFY.resendIn(countdown.remaining) : VERIFY.resend}
              inactive={countdown.counting}
              pending={resendPending}
              onClick={resend}
            />
            {resendFailed ? <AlertMessage message={VERIFY.resendError} /> : null}
          </>
        ) : null}
        <FormField
          id="email"
          label={LOGIN.email}
          ref={emailRef}
          type="email"
          inputMode="email"
          autoComplete="email"
          autoCapitalize="none"
          spellCheck={false}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={errors.email}
        />
        <FormField
          id="password"
          label={LOGIN.password}
          ref={passwordRef}
          type={visible ? "text" : "password"}
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
          action={<PasswordToggle visible={visible} onToggle={() => setVisible((v) => !v)} />}
          labelAction={
            <Button asChild variant="link" size="sm" className="min-h-touch-target -mr-3">
              <Link href={ROUTES.forgotPassword}>{LOGIN.forgotPassword}</Link>
            </Button>
          }
        />
        <Button
          type="submit"
          className="mt-2 w-full min-h-12"
          aria-disabled={pending ? "true" : undefined}
        >
          {pending ? <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : null}
          {LOGIN.submit}
        </Button>
      </form>
      <p className="flex flex-wrap items-center gap-x-1 text-body text-muted-foreground">
        {LOGIN.noAccount}
        <Button asChild variant="link" size="sm" className="min-h-touch-target px-1">
          <Link href={ROUTES.register}>{LOGIN.registerLink}</Link>
        </Button>
      </p>
    </AuthCard>
  );
}
