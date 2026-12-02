"use client";

import { Button } from "@/components/ui/button";
import { useSignOut } from "@/lib/auth/use-sign-out";
import { ADMIN } from "@/lib/auth/strings";

export function SignOutButton() {
  const signOut = useSignOut();

  return (
    <Button
      type="button"
      variant="outline"
      className="min-h-touch-target"
      onClick={() => void signOut()}
    >
      {ADMIN.signOut}
    </Button>
  );
}
