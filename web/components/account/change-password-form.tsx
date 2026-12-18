"use client";

import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { ChevronDown, Loader2 } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import { PasswordField } from "@/components/ui/password-field";
import { REGISTER_ERRORS, RESET_ERRORS } from "@/lib/auth/strings";
import { MIN_PASSWORD_LENGTH } from "@/lib/auth/validate";
import { easeOut, duration, useMotionSafe } from "@/lib/motion";
import { getSupabase } from "@/lib/supabase/client";
import { ACCOUNT } from "@/lib/strings";

type Field = "current" | "next" | "confirm";
type Errors = Partial<Record<Field, string>>;

export function ChangePasswordForm({ email }: { email: string }) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [alert, setAlert] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);
  const currentRef = useRef<HTMLInputElement>(null);
  const nextRef = useRef<HTMLInputElement>(null);
  const confirmRef = useRef<HTMLInputElement>(null);
  const panelId = useId();
  const { reduced } = useMotionSafe();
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

  const panelMotion = reduced
    ? { initial: false as const, transition: { duration: 0 } }
    : {
        initial: { height: 0, opacity: 0 },
        animate: { height: "auto", opacity: 1 },
        exit: { height: 0, opacity: 0 },
        transition: { duration: duration.base, ease: easeOut },
      };

  return (
    <div className="flex flex-col gap-4">
      <Button
        ref={triggerRef}
        type="button"
        variant="outline"
        className="min-h-touch-target self-start"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => {
          if (!open) setOpen(true);
          else if (!pending) reset();
        }}
      >
        {ACCOUNT.changePassword}
        <ChevronDown
          aria-hidden="true"
          className={`transition-transform motion-reduce:transition-none ${open ? "rotate-180" : ""}`}
        />
      </Button>
      <AnimatePresence initial={false}>
        {open ? (
          <motion.div
            key="panel"
            id={panelId}
            {...panelMotion}
            className="-mx-1 overflow-hidden px-1"
          >
            <form
              noValidate
              onSubmit={onSubmit}
              aria-busy={pending || undefined}
              className="flex flex-col gap-4 py-1"
            >
              {alert ? <AlertMessage ref={alertRef} message={alert} /> : null}
              <PasswordField
                id="current-password"
                label={ACCOUNT.currentPassword}
                ref={currentRef}
                autoComplete="current-password"
                value={current}
                onChange={(event) => setCurrent(event.target.value)}
                error={errors.current}
                showLabel={ACCOUNT.showCurrentPassword}
                hideLabel={ACCOUNT.hideCurrentPassword}
              />
              <PasswordField
                id="new-password"
                label={ACCOUNT.newPassword}
                ref={nextRef}
                autoComplete="new-password"
                value={next}
                onChange={(event) => setNext(event.target.value)}
                error={errors.next}
                showLabel={ACCOUNT.showNewPassword}
                hideLabel={ACCOUNT.hideNewPassword}
              />
              <PasswordField
                id="confirm-password"
                label={ACCOUNT.confirmPassword}
                ref={confirmRef}
                autoComplete="new-password"
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
                error={errors.confirm}
                showLabel={ACCOUNT.showConfirmPassword}
                hideLabel={ACCOUNT.hideConfirmPassword}
              />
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
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
