import type { Draft } from "@/lib/auth/draft";

export type Role = "user" | "editor" | "admin";

// Only app_metadata.user_role counts; the top-level `role` claim is never read.
export function roleFromClaims(claims: unknown): Role {
  const meta = (claims as { app_metadata?: { user_role?: unknown } } | null | undefined)
    ?.app_metadata;
  const role = meta?.user_role;
  return role === "admin" || role === "editor" ? role : "user";
}

const UNSAFE_CHARS = /[\\\s\u0000-\u001f\u007f]/;

// A same-origin path outside /auth/, or "/".
export function safeReturnTo(value: unknown): string {
  if (typeof value !== "string" || !value.startsWith("/") || UNSAFE_CHARS.test(value)) {
    return "/";
  }
  try {
    const url = new URL(value, "http://x");
    if (url.origin !== "http://x") return "/";
    if (url.pathname === "/auth" || url.pathname.startsWith("/auth/")) return "/";
  } catch {
    return "/";
  }
  return value;
}

// `next` is the path a guard sent the visitor away from (?next= on the login URL).
export function landingFor(role: Role, draft: Draft | null, next?: string | null): string {
  if (draft) return safeReturnTo(draft.returnTo);
  if (next) return safeReturnTo(next);
  return role === "user" ? "/" : "/admin";
}
