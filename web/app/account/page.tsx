import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Toaster } from "sonner";

import { AccountHeading } from "@/components/account/account-heading";
import { ChangePasswordForm } from "@/components/account/change-password-form";
import { HistorySection } from "@/components/account/history-section";
import { SignOutButton } from "@/components/account/sign-out-button";
import { BlurFade } from "@/components/ui/blur-fade";
import { ROUTES } from "@/lib/auth/strings";
import { getServerSupabase } from "@/lib/supabase/server";
import { ACCOUNT } from "@/lib/strings";

export const metadata: Metadata = { title: ACCOUNT.title };

// Per-request even without env at build time, or the redirect would be baked in.
export const dynamic = "force-dynamic";

// proxy.ts redirects guests first; this re-checks the session claims.
export default async function AccountPage() {
  const loginWithReturn = `${ROUTES.login}?next=${encodeURIComponent(ROUTES.account)}`;
  const supabase = await getServerSupabase();
  if (!supabase) redirect(loginWithReturn);

  let claims: { email?: unknown } | null = null;
  try {
    const { data } = await supabase.auth.getClaims();
    claims = data?.claims ?? null;
  } catch {
    claims = null;
  }
  if (!claims) redirect(loginWithReturn);
  const email = typeof claims.email === "string" ? claims.email : "";

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-reading flex-col gap-6 px-4 py-6 sm:py-12">
      <Link
        href={ROUTES.home}
        className="min-h-touch-target self-start py-2 text-body-sm underline underline-offset-4"
      >
        {ACCOUNT.back}
      </Link>
      <AccountHeading>{ACCOUNT.title}</AccountHeading>
      <div data-testid="account-panel" className="flex flex-col divide-y divide-border">
        <BlurFade delay={0.04} duration={0.3} offset={4}>
          <section aria-labelledby="login-info-heading" className="flex flex-col gap-3 py-8">
            <h2 id="login-info-heading" className="text-title font-semibold">
              {ACCOUNT.loginInfoHeading}
            </h2>
            <div className="flex flex-col gap-1">
              <p className="text-label text-muted-foreground">{ACCOUNT.emailHeading}</p>
              <p className="text-body break-all">{email}</p>
              <p className="text-caption text-muted-foreground">{ACCOUNT.emailHelper}</p>
            </div>
          </section>
        </BlurFade>
        <BlurFade delay={0.1} duration={0.3} offset={4}>
          <section aria-labelledby="password-heading" className="flex flex-col gap-3 py-8">
            <h2 id="password-heading" className="text-title font-semibold">
              {ACCOUNT.passwordHeading}
            </h2>
            <p className="text-body-sm text-muted-foreground">{ACCOUNT.passwordHint}</p>
            <ChangePasswordForm email={email} />
          </section>
        </BlurFade>
        <BlurFade delay={0.16} duration={0.3} offset={4}>
          <div className="py-8">
            <HistorySection />
          </div>
        </BlurFade>
        <BlurFade delay={0.22} duration={0.3} offset={4}>
          <section aria-label={ACCOUNT.signOut} className="py-8">
            <SignOutButton />
          </section>
        </BlurFade>
      </div>
      <Toaster />
    </main>
  );
}
