import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { SignOutButton } from "@/components/auth/sign-out-button";
import { roleFromClaims } from "@/lib/auth/landing";
import { ADMIN, ROUTES } from "@/lib/auth/strings";
import { getServerSupabase } from "@/lib/supabase/server";

export const metadata: Metadata = { title: "Quản trị" };

// Per-request even without env at build time, or the redirect would be baked in.
export const dynamic = "force-dynamic";

// Placeholder. proxy.ts guards /admin first; this re-checks the claims.
export default async function AdminPage() {
  const supabase = await getServerSupabase();
  if (!supabase) redirect(ROUTES.login);
  const { data } = await supabase.auth.getClaims();
  if (!data?.claims) redirect(ROUTES.login);
  const role = roleFromClaims(data.claims);
  if (role === "user") redirect(ROUTES.home);

  return (
    <main className="mx-auto flex min-h-dvh max-w-reading flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-display">{ADMIN.title}</h1>
      <p className="text-body text-muted-foreground">{ADMIN.role(role)}</p>
      <SignOutButton />
    </main>
  );
}
