"use client";

import { Loader2 } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { useSignOut } from "@/lib/auth/use-sign-out";
import { ACCOUNT } from "@/lib/strings";

// The account page's sign-out keeps the button on screen while the local
// session clears, so the action never looks like a dead click.
export function SignOutButton() {
  const signOut = useSignOut();
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);

  async function onClick() {
    if (pendingRef.current) return;
    pendingRef.current = true;
    setPending(true);
    try {
      await signOut();
    } finally {
      pendingRef.current = false;
      setPending(false);
    }
  }

  return (
    <Button
      type="button"
      variant="outline"
      aria-busy={pending || undefined}
      aria-disabled={pending || undefined}
      className="min-h-touch-target"
      onClick={() => void onClick()}
    >
      {pending ? (
        <Loader2 aria-hidden="true" className="animate-spin motion-reduce:animate-none" />
      ) : null}
      {ACCOUNT.signOut}
    </Button>
  );
}
