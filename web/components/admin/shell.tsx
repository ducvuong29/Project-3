"use client";

import { ExternalLink, FileText, Inbox, Upload } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/ui/brand-mark";
import { Button } from "@/components/ui/button";
import { SignOutButton } from "@/components/auth/sign-out-button";
import { transition } from "@/lib/motion";
import { ADMIN_ROUTES, ADMIN_SHELL } from "@/lib/strings";
import { cn } from "@/lib/utils";

const NAV = [
  {
    href: ADMIN_ROUTES.home,
    label: ADMIN_SHELL.documents,
    icon: FileText,
    exact: true,
  },
  {
    href: ADMIN_ROUTES.upload,
    label: ADMIN_SHELL.upload,
    icon: Upload,
    exact: false,
  },
  {
    href: ADMIN_ROUTES.review,
    label: ADMIN_SHELL.review,
    icon: Inbox,
    exact: false,
  },
] as const;

function isActive(pathname: string, href: string, exact: boolean): boolean {
  if (exact) return pathname === href;
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? "";

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[240px_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only rounded-md bg-surface text-label text-primary underline focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:flex focus:min-h-touch-target focus:items-center focus:border focus:border-border-strong focus:px-4"
      >
        {ADMIN_SHELL.skipLink}
      </a>
      <aside className="flex flex-col gap-6 border-b border-border bg-surface-muted p-4 lg:sticky lg:top-0 lg:h-dvh lg:py-6 lg:border-r lg:border-b-0">
        <div className="flex items-center gap-2">
          <BrandMark className="size-7" />
          <span className="text-body font-semibold">{ADMIN_SHELL.brand}</span>
        </div>
        <nav
          aria-label={ADMIN_SHELL.navLabel}
          className="flex flex-wrap gap-1 lg:flex-col"
        >
          {NAV.map(({ href, label, icon: Icon, exact }) => {
            const active = isActive(pathname, href, exact);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative flex min-h-touch-target items-center gap-2 rounded-lg px-3 text-body-sm font-medium transition-colors",
                  active
                    ? "text-primary"
                    : "text-muted-foreground hover:bg-surface hover:text-foreground",
                )}
              >
                {active ? (
                  <motion.span
                    layoutId="admin-nav-active"
                    transition={transition.base}
                    aria-hidden="true"
                    className="absolute inset-0 rounded-lg bg-primary-tint"
                  />
                ) : null}
                <Icon aria-hidden="true" className="relative size-4" />
                <span className="relative">{label}</span>
              </Link>
            );
          })}
        </nav>
        <div className="flex flex-wrap items-center gap-2 lg:mt-auto lg:flex-col lg:items-stretch">
          <Button asChild variant="ghost" className="min-h-touch-target">
            <a href="/" target="_blank" rel="noreferrer">
              <ExternalLink aria-hidden="true" />
              {ADMIN_SHELL.openCitizen}
            </a>
          </Button>
          <SignOutButton />
        </div>
      </aside>
      <div className="min-w-0 bg-surface">
        <main
          id="main"
          tabIndex={-1}
          className="mx-auto flex w-full max-w-admin flex-col gap-6 px-gutter-mobile py-6 outline-none sm:px-gutter-tablet lg:px-gutter-desktop lg:py-12"
        >
          {children}
        </main>
      </div>
    </div>
  );
}
