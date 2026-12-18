"use client";

import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { Loader2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { AlertMessage } from "@/components/auth/alert-message";
import { FormField } from "@/components/auth/form-field";
import { PasswordToggle } from "@/components/auth/password-toggle";
import { Button } from "@/components/ui/button";
import { REGISTER_ERRORS, RESET_ERRORS } from "@/lib/auth/strings";
import { MIN_PASSWORD_LENGTH } from "@/lib/auth/validate";
import { getSupabase } from "@/lib/supabase/client";
import { ACCOUNT } from "@/lib/strings";

type Field = "current" | "next" | "confirm";
type Errors = Partial<Record<Field, string>>;

export function ChangePasswordForm({ email }: { email: string }) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [visible, setVisible] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [alert, setAlert] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);
  const currentRef = useRef<HTMLInputElement>(null);
  const nextRef = useRef<HTMLInputElement>(null);
  const confirmRef = useRef<HTMLInputElement>(null);
  const refs = { current: currentRef, next: nextRef, confirm: confirmRef };

  useEffect(() => {
    if (open) currentRef.current?.focus();
  }, [open]);

  useEffect(() => {
    if (alert) alertRef.current?.focus();
  }, [alert]);

  function reset() {
    setCurrent("");
    setNext("");
    setConfirm("");
    setVisible(false);
    setErrors({});
    setAlert(null);
    setOpen(false);
    requestAnimationFrame(() => triggerRef.current?.focus());
  }

  function fail(field: Field, message: string) {
    setErrors({ [field]: message });
    refs[field].current?.focus();
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current) return;
    setAlert(null);
    setErrors({});

    if (current === "") {
      fail("current", ACCOUNT.currentWrong);
      return;
    }
    if ([...next].length < MIN_PASSWORD_LENGTH) {
      fail("next", REGISTER_ERRORS.password);
      return;
    }
    if (confirm !== next) {
      fail("confirm", REGISTER_ERRORS.confirm);
      return;
    }

    pendingRef.current = true;
    setPending(true);
    try {
      const supabase = getSupabase();
      const reauth = await supabase.auth.signInWithPassword({ email, password: current });
      if (reauth.error) {
        if (reauth.error.code === "invalid_credentials") fail("current", ACCOUNT.currentWrong);
        else if (isAuthRetryableFetchError(reauth.error) || reauth.error.status === 429) {
          setAlert(RESET_ERRORS.network);
        } else setAlert(ACCOUNT.passwordFailed);
        return;
      }
      const { error } = await supabase.auth.updateUser({ password: next });
      if (!error) {
        toast.success(ACCOUNT.passwordChanged);
        reset();
        return;
      }
      if (error.code === "same_password") fail("next", RESET_ERRORS.samePassword);
      else if (error.code === "weak_password") fail("next", RESET_ERRORS.weakPassword);
      else if (isAuthRetryableFetchError(error) || error.status === 429) {
        setAlert(RESET_ERRORS.network);
      } else setAlert(ACCOUNT.passwordFailed);
    } catch {
      setAlert(RESET_ERRORS.network);
    } finally {
      pendingRef.current = false;
      setPending(false);
    }
  }

  if (!open) {
    return (
      <Button
        ref={triggerRef}
        type="button"
        variant="outline"
        className="min-h-touch-target self-start"
        onClick={() => setOpen(true)}
      >
        {ACCOUNT.changePassword}
      </Button>
    );
  }

  return (
    <form
      noValidate
      onSubmit={onSubmit}
      aria-busy={pending || undefined}
      className="flex flex-col gap-4"
    >
      {alert ? <AlertMessage ref={alertRef} message={alert} /> : null}
      <FormField
        id="current-password"
        label={ACCOUNT.currentPassword}
        ref={currentRef}
        type={visible ? "text" : "password"}
        autoComplete="current-password"
        value={current}
        onChange={(event) => setCurrent(event.target.value)}
        error={errors.current}
      />
      <FormField
        id="new-password"
        label={ACCOUNT.newPassword}
        ref={nextRef}
        type={visible ? "text" : "password"}
        autoComplete="new-password"
        value={next}
        onChange={(event) => setNext(event.target.value)}
        error={errors.next}
      />
      <FormField
        id="confirm-password"
        label={ACCOUNT.confirmPassword}
        ref={confirmRef}
        type={visible ? "text" : "password"}
        autoComplete="new-password"
        value={confirm}
        onChange={(event) => setConfirm(event.target.value)}
        error={errors.confirm}
      />
      <PasswordToggle labelled className="-ml-3 self-start" visible={visible} onToggle={() => setVisible((v) => !v)} />
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          className="min-h-touch-target"
          aria-disabled={pending ? "true" : undefined}
        >
          {pending ? <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : null}
          {ACCOUNT.savePassword}
        </Button>
        <Button
          type="button"
          variant="ghost"
          className="min-h-touch-target"
          disabled={pending}
          onClick={reset}
        >
          {ACCOUNT.cancel}
        </Button>
      </div>
    </form>
  );
}
