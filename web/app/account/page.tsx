import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Toaster } from "sonner";

import { AccountHeading } from "@/components/account/account-heading";
import { ChangePasswordForm } from "@/components/account/change-password-form";
import { HistorySection } from "@/components/account/history-section";
import { SignOutButton } from "@/components/account/sign-out-button";
import { Card } from "@/components/ui/card";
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
    <main className="mx-auto flex min-h-dvh w-full max-w-reading flex-col gap-5 px-4 py-6 sm:py-10">
      <Link
        href={ROUTES.home}
        className="min-h-touch-target self-start py-2 text-body-sm underline underline-offset-4"
      >
        {ACCOUNT.back}
      </Link>
      <AccountHeading>{ACCOUNT.title}</AccountHeading>
      <Card data-testid="account-panel" className="gap-8 rounded-2xl border-border bg-surface p-5 sm:p-8">
        <section aria-labelledby="email-heading" className="flex flex-col gap-2">
          <h2 id="email-heading" className="text-body font-semibold">
            {ACCOUNT.emailHeading}
          </h2>
          <p className="text-body-sm break-all">{email}</p>
          <p className="text-caption text-muted-foreground">{ACCOUNT.emailHelper}</p>
        </section>
        <section aria-labelledby="password-heading" className="flex flex-col gap-4 border-t border-border pt-8">
          <h2 id="password-heading" className="text-body font-semibold">
            {ACCOUNT.passwordHeading}
          </h2>
          <ChangePasswordForm email={email} />
        </section>
        <HistorySection />
        <section aria-label={ACCOUNT.signOut} className="border-t border-border pt-8">
          <SignOutButton />
        </section>
      </Card>
      <Toaster />
    </main>
  );
}
