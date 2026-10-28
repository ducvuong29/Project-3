import type { Metadata } from "next";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { Toaster } from "sonner";

import { AdminShell } from "@/components/admin/shell";
import { roleFromClaims } from "@/lib/auth/landing";
import { getServerSupabase } from "@/lib/supabase/server";
import { ADMIN_ROUTES, ADMIN_SHELL } from "@/lib/strings";

export const metadata: Metadata = { title: ADMIN_SHELL.title };

// Per-request even without env at build time, or the redirect would be baked in.
export const dynamic = "force-dynamic";

// proxy.ts guards /admin first; this re-checks only app_metadata.user_role.
export default async function AdminLayout({
  children,
}: {
  children: ReactNode;
}) {
  const supabase = await getServerSupabase();
  if (!supabase) redirect(ADMIN_ROUTES.login);

  let claims: unknown = null;
  try {
    const { data } = await supabase.auth.getClaims();
    claims = data?.claims ?? null;
  } catch {
    claims = null;
  }
  if (!claims) redirect(ADMIN_ROUTES.login);
  if (roleFromClaims(claims) === "user") redirect(ADMIN_ROUTES.forbidden);

  return (
    <>
      <AdminShell>{children}</AdminShell>
      <Toaster />
    </>
  );
}
