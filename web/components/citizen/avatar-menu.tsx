"use client";

import { LogOut, UserRound } from "lucide-react";
import Link from "next/link";
import { DropdownMenu } from "radix-ui";

import { ROUTES } from "@/lib/auth/strings";
import { useSignOut } from "@/lib/auth/use-sign-out";
import { CITIZEN_HEADER } from "@/lib/strings";

export function AvatarMenu() {
  const signOut = useSignOut();

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          aria-label={CITIZEN_HEADER.accountMenu}
          className="flex size-11 min-h-touch-target min-w-touch-target items-center justify-center rounded-full border border-border-strong bg-surface text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
        >
          <UserRound aria-hidden="true" className="size-5" />
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={6}
          className="z-50 min-w-40 rounded-md border border-border bg-surface p-1 shadow-overlay"
        >
          <DropdownMenu.Item
            asChild
            className="flex min-h-touch-target cursor-pointer items-center gap-2 rounded-sm px-2 text-body-sm text-foreground outline-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground"
          >
            <Link href={ROUTES.account}>
              <UserRound aria-hidden="true" className="size-4" />
              {CITIZEN_HEADER.accountMenu}
            </Link>
          </DropdownMenu.Item>
          <DropdownMenu.Item
            onSelect={() => void signOut()}
            className="flex min-h-touch-target cursor-pointer items-center gap-2 rounded-sm px-2 text-body-sm text-foreground outline-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground"
          >
            <LogOut aria-hidden="true" className="size-4" />
            {CITIZEN_HEADER.signOut}
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
