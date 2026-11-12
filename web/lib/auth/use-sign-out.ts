"use client";

import { useRouter } from "next/navigation";
import { useCallback, useRef } from "react";

import { ROUTES } from "@/lib/auth/strings";
import { getSupabase } from "@/lib/supabase/client";

// Signs out this device only; other devices keep their sessions. Shared by the
// admin sign-out button and the citizen avatar menu.
export function useSignOut(): () => Promise<void> {
  const router = useRouter();
  const busyRef = useRef(false);

  return useCallback(async () => {
    if (busyRef.current) return;
    busyRef.current = true;
    try {
      await getSupabase().auth.signOut({ scope: "local" });
    } catch {
      // The local session is cleared on a best-effort basis; leave regardless.
    }
    router.replace(ROUTES.home);
    router.refresh();
    busyRef.current = false;
  }, [router]);
}
