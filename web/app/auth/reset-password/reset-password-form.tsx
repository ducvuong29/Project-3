"use client";

import {
  isAuthRetryableFetchError,
  isAuthSessionMissingError,
  type AuthError,
} from "@supabase/supabase-js";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { AlertMessage } from "@/components/auth/alert-message";
import { AuthCard } from "@/components/auth/auth-card";
import { FormField } from "@/components/auth/form-field";
import { PasswordToggle } from "@/components/auth/password-toggle";
import { Button } from "@/components/ui/button";
import { RESET, RESET_ERRORS, RESET_LINK, ROUTES } from "@/lib/auth/strings";
import { validateReset } from "@/lib/auth/validate";
import { getSupabase, MissingSupabaseEnvError } from "@/lib/supabase/client";

// checking: H1 only. form: a usable recovery session. link: expired or used
// link, no form. network: could not tell (the link may be unused), no form.
type Phase = "checking" | "form" | "link" | "network";
type FormAlert = "network" | "generic";

const LOGIN_AFTER_RESET = `${ROUTES.login}?notice=password_reset`;

function isLinkError(error: AuthError): boolean {
  return (
    isAuthSessionMissingError(error) ||
    error.status === 401 ||
    error.status === 403 ||
    error.code === "reauthentication_needed"
  );
}

export function ResetPasswordForm() {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>("checking");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [alert, setAlert] = useState<FormAlert | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);
  const linkRef = useRef<HTMLAnchorElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    async function arrive() {
      let next: Phase;
      try {
        const { data, error } = await getSupabase().auth.getClaims();
        if (data?.claims) next = "form";
        else next = error && isAuthRetryableFetchError(error) ? "network" : "link";
      } catch (thrown) {
        next = thrown instanceof MissingSupabaseEnvError ? "link" : "network";
      }
      if (!cancelled) setPhase(next);
    }
    void arrive();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (phase === "form") headingRef.current?.focus();
    else if (phase === "link") linkRef.current?.focus();
    else if (phase === "network") alertRef.current?.focus();
  }, [phase]);

  useEffect(() => {
    if (alert) alertRef.current?.focus();
  }, [alert]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current) return;
    setAlert(null);

    const issue = validateReset({ password });
    setFieldError(issue ?? undefined);
    if (issue) {
      passwordRef.current?.focus();
      return;
    }

    pendingRef.current = true;
    setPending(true);
    try {
      const supabase = getSupabase();
      const { error } = await supabase.auth.updateUser({ password });
      if (!error) {
        try {
          // Revokes the other devices; best-effort, the local session is cleared either way.
          await supabase.auth.signOut({ scope: "global" });
        } catch {
          // Still navigate.
        }
        router.replace(LOGIN_AFTER_RESET);
        return; // stay pending while navigating
      }
      if (isLinkError(error)) setPhase("link");
      else if (error.code === "same_password") fail(RESET_ERRORS.samePassword);
      else if (error.code === "weak_password") fail(RESET_ERRORS.weakPassword);
      else if (isAuthRetryableFetchError(error) || error.status === 429) setAlert("network");
      else setAlert("generic");
    } catch {
      setAlert("network");
    }
    pendingRef.current = false;
    setPending(false);
  }

  function fail(message: string) {
    setFieldError(message);
    passwordRef.current?.focus();
  }

  const heading = (
    <h1 ref={headingRef} tabIndex={-1} className="text-display">
      {RESET.title}
    </h1>
  );

  // Every phase, including the dead ends, keeps a way back to G3.
  const toLogin = (
    <Button asChild variant="link" size="sm" className="min-h-touch-target self-start -mx-3">
      <Link href={ROUTES.login}>{RESET.toLogin}</Link>
    </Button>
  );

  if (phase === "checking") return <AuthCard>{heading}{toLogin}</AuthCard>;

  if (phase === "link" || phase === "network") {
    return (
      <AuthCard>
        {heading}
        {phase === "link" ? (
          <AlertMessage
            message={RESET_LINK.message}
            action={
              <Button
                asChild
                variant="link"
                size="sm"
                className="min-h-touch-target -mx-3 text-foreground"
              >
                <Link ref={linkRef} href={ROUTES.forgotPassword}>
                  {RESET_LINK.action}
                </Link>
              </Button>
            }
          />
        ) : (
          <AlertMessage ref={alertRef} message={RESET_ERRORS.network} />
        )}
        {toLogin}
      </AuthCard>
    );
  }

  return (
    <AuthCard>
      {heading}
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
        {alert ? <AlertMessage ref={alertRef} message={RESET_ERRORS[alert]} /> : null}
        <FormField
          id="password"
          label={RESET.password}
          ref={passwordRef}
          type={visible ? "text" : "password"}
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={fieldError}
          hint={RESET.passwordHint}
          action={<PasswordToggle visible={visible} onToggle={() => setVisible((v) => !v)} />}
        />
        <Button
          type="submit"
          className="mt-2 w-full min-h-12"
          aria-disabled={pending ? "true" : undefined}
        >
          {pending ? <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : null}
          {RESET.submit}
        </Button>
      </form>
      {toLogin}
    </AuthCard>
  );
}
