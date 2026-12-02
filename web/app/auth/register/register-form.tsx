"use client";

import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { AlertMessage } from "@/components/auth/alert-message";
import { AuthCard } from "@/components/auth/auth-card";
import { FormField } from "@/components/auth/form-field";
import { PasswordToggle } from "@/components/auth/password-toggle";
import { Button } from "@/components/ui/button";
import { writePendingEmail } from "@/lib/auth/pending-email";
import { emailRedirectTo } from "@/lib/auth/redirect";
import { REGISTER, REGISTER_ERRORS, ROUTES } from "@/lib/auth/strings";
import { normalizeEmail, validateSignUp, type SignUpField } from "@/lib/auth/validate";
import { getSupabase } from "@/lib/supabase/client";

type FormAlert = "network" | "generic" | "rateLimit";

export function RegisterForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [visible, setVisible] = useState(false);
  const [errors, setErrors] = useState<Partial<Record<SignUpField, string>>>({});
  const [alert, setAlert] = useState<FormAlert | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const alertRef = useRef<HTMLDivElement>(null);
  const fieldRefs = {
    email: useRef<HTMLInputElement>(null),
    password: useRef<HTMLInputElement>(null),
    confirm: useRef<HTMLInputElement>(null),
  };

  useEffect(() => {
    if (alert) alertRef.current?.focus();
  }, [alert]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current) return;
    setAlert(null);

    const issues = validateSignUp({ email, password, confirm });
    setErrors(Object.fromEntries(issues.map((issue) => [issue.field, issue.message])));
    if (issues.length > 0) {
      fieldRefs[issues[0].field].current?.focus();
      return;
    }

    pendingRef.current = true;
    setPending(true);
    const normalized = normalizeEmail(email);
    try {
      const { error } = await getSupabase().auth.signUp({
        email: normalized,
        password,
        options: { emailRedirectTo: emailRedirectTo() },
      });
      if (error) {
        setAlert(
          error.status === 429 ? "rateLimit" : isAuthRetryableFetchError(error) ? "network" : "generic",
        );
      } else {
        writePendingEmail(normalized);
        router.push(ROUTES.verifyEmail);
        return; // stay pending while navigating
      }
    } catch {
      setAlert("network");
    }
    pendingRef.current = false;
    setPending(false);
  }

  return (
    <AuthCard>
      <div className="flex flex-col gap-2">
        <h1 className="text-display">{REGISTER.title}</h1>
        <p className="text-body text-muted-foreground">{REGISTER.subline}</p>
      </div>
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
        {alert ? <AlertMessage ref={alertRef} message={REGISTER_ERRORS[alert]} /> : null}
        <FormField
          id="email"
          label={REGISTER.email}
          ref={fieldRefs.email}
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
          label={REGISTER.password}
          ref={fieldRefs.password}
          type={visible ? "text" : "password"}
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
          hint={REGISTER.passwordHint}
          action={<PasswordToggle visible={visible} onToggle={() => setVisible((v) => !v)} />}
        />
        <FormField
          id="confirm"
          label={REGISTER.confirm}
          ref={fieldRefs.confirm}
          type={visible ? "text" : "password"}
          autoComplete="new-password"
          value={confirm}
          onChange={(event) => setConfirm(event.target.value)}
          error={errors.confirm}
        />
        <Button
          type="submit"
          className="mt-2 w-full min-h-12"
          aria-disabled={pending ? "true" : undefined}
        >
          {pending ? <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : null}
          {REGISTER.submit}
        </Button>
      </form>
      <div className="flex flex-col gap-3">
        <Button asChild variant="link" size="sm" className="min-h-touch-target self-start -mx-3">
          <Link href={ROUTES.login}>{REGISTER.loginLink}</Link>
        </Button>
        <p className="text-caption text-muted-foreground">{REGISTER.disclaimer}</p>
      </div>
    </AuthCard>
  );
}
