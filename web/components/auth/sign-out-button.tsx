"use client";

import { useRouter } from "next/navigation";
import { useRef } from "react";

import { Button } from "@/components/ui/button";
import { ADMIN } from "@/lib/auth/strings";
import { getSupabase } from "@/lib/supabase/client";

// Signs out this device only; other devices keep their sessions.
export function SignOutButton() {
  const router = useRouter();
  const busyRef = useRef(false);

  async function signOut() {
    if (busyRef.current) return;
    busyRef.current = true;
    try {
      await getSupabase().auth.signOut({ scope: "local" });
    } catch {
      // The local session is cleared on a best-effort basis; leave regardless.
    }
    router.replace("/");
    router.refresh();
    busyRef.current = false;
  }

  return (
    <Button type="button" variant="outline" className="min-h-12" onClick={signOut}>
      {ADMIN.signOut}
    </Button>
  );
}
