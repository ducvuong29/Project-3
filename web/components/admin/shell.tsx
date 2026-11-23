"use client";

import { ExternalLink, FileText, Scale, Upload } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { SignOutButton } from "@/components/auth/sign-out-button";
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
] as const;

function isActive(pathname: string, href: string, exact: boolean): boolean {
  if (exact) return pathname === href;
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? "";

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[240px_minmax(0,1fr)]">
      <aside className="flex flex-col gap-4 border-b border-border-strong bg-surface p-4 lg:border-r lg:border-b-0">
        <div className="flex items-center gap-2">
          <Scale aria-hidden="true" className="size-5 text-primary" />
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
                  "flex min-h-touch-target items-center gap-2 rounded-lg px-3 text-body-sm font-semibold transition-colors",
                  active
                    ? "bg-primary-tint text-primary"
                    : "text-foreground hover:bg-surface-muted",
                )}
              >
                <Icon aria-hidden="true" className="size-4" />
                {label}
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
      <div className="min-w-0">
        <main className="mx-auto w-full max-w-content px-gutter-mobile py-6 sm:px-gutter-tablet lg:px-gutter-desktop">
          {children}
        </main>
      </div>
    </div>
  );
}
