"use client";

import { useEffect, useState } from "react";

import { SignOutButton } from "@/components/auth/sign-out-button";
import { getSupabase } from "@/lib/supabase/client";

// Client-side so the home page stays static: the button appears after mount.
export function SessionControls() {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let unsubscribe: (() => void) | undefined;
    async function check() {
      try {
        const supabase = getSupabase();
        // Sign-out does not remount this component, so follow auth changes.
        const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
          if (!cancelled) setSignedIn(Boolean(session));
        });
        unsubscribe = () => listener.subscription.unsubscribe();
        if (cancelled) {
          unsubscribe();
          return;
        }
        const { data } = await supabase.auth.getClaims();
        if (!cancelled) setSignedIn(Boolean(data?.claims));
      } catch {
        // Missing env or network failure: stay signed out.
      }
    }
    void check();
    return () => {
      cancelled = true;
      unsubscribe?.();
    };
  }, []);

  return signedIn ? <SignOutButton /> : null;
}
