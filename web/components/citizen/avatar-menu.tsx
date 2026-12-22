"use client";

import { LayoutDashboard, LogOut, UserRound } from "lucide-react";
import Link from "next/link";
import { DropdownMenu } from "radix-ui";

import { Button } from "@/components/ui/button";
import { ROUTES } from "@/lib/auth/strings";
import { useSignOut } from "@/lib/auth/use-sign-out";
import { CITIZEN_HEADER } from "@/lib/strings";

export function AvatarMenu({
  initial,
  isStaff,
}: {
  initial: string;
  isStaff: boolean;
}) {
  const signOut = useSignOut();

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={CITIZEN_HEADER.accountMenu}
          className="min-h-touch-target min-w-touch-target rounded-full bg-primary-tint-strong text-body font-semibold text-primary hover:bg-primary-tint-strong"
        >
          <span aria-hidden="true">{initial}</span>
        </Button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={6}
          className="z-50 min-w-40 rounded-md border border-border bg-surface p-1 shadow-overlay"
        >
          <DropdownMenu.Item
            asChild
            className="flex min-h-touch-target cursor-pointer items-center gap-2 rounded-sm px-2 text-body-sm text-foreground data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground"
          >
            <Link href={ROUTES.account}>
              <UserRound aria-hidden="true" className="size-4" />
              {CITIZEN_HEADER.accountMenu}
            </Link>
          </DropdownMenu.Item>
          {isStaff ? (
            <DropdownMenu.Item
              asChild
              className="flex min-h-touch-target cursor-pointer items-center gap-2 rounded-sm px-2 text-body-sm text-foreground data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground"
            >
              <Link href={ROUTES.admin}>
                <LayoutDashboard aria-hidden="true" className="size-4" />
                {CITIZEN_HEADER.adminLink}
              </Link>
            </DropdownMenu.Item>
          ) : null}
          <DropdownMenu.Item
            onSelect={() => void signOut()}
            className="flex min-h-touch-target cursor-pointer items-center gap-2 rounded-sm px-2 text-body-sm text-foreground data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground"
          >
            <LogOut aria-hidden="true" className="size-4" />
            {CITIZEN_HEADER.signOut}
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
