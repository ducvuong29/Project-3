// Session fixtures for the fake auth backend. The cookie name follows
// supabase-js: `sb-${new URL(supabaseUrl).hostname.split(".")[0]}-auth-token`,
// and @supabase/ssr stores the session as `base64-` + base64url(JSON).
import type { BrowserContext } from "@playwright/test";

export const APP_ORIGIN = `http://localhost:${process.env.E2E_PORT ?? "3000"}`;
export const BACKEND_ORIGIN = "http://127.0.0.1:4100";
export const SESSION_COOKIE = "sb-127-auth-token";

export type E2eRole = "admin" | "editor" | "user";

export const E2E_USER_ID = "00000000-0000-4000-8000-0000000000aa";

function encode(value: unknown): string {
  return Buffer.from(JSON.stringify(value), "utf8").toString("base64url");
}

function sessionFor(role: E2eRole) {
  const issued = Math.floor(Date.now() / 1000);
  const expires = issued + 3600;
  const token = [
    encode({ alg: "HS256", typ: "JWT" }),
    encode({
      sub: E2E_USER_ID,
      aud: "authenticated",
      role: "authenticated",
      app_metadata: { user_role: role },
      user_metadata: {},
      iat: issued,
      exp: expires,
    }),
    "c2ln", // dummy signature: valid base64url shape, never verified (HS256)
  ].join(".");
  return {
    access_token: token,
    token_type: "bearer",
    expires_in: 3600,
    expires_at: expires,
    refresh_token: "e2e-refresh-token",
    user: {
      id: E2E_USER_ID,
      aud: "authenticated",
      role: "authenticated",
      email: `${role}@example.test`,
      email_confirmed_at: "2026-01-01T00:00:00Z",
      app_metadata: { user_role: role },
      user_metadata: {},
      created_at: "2026-01-01T00:00:00Z",
    },
  };
}

export function sessionCookieValue(role: E2eRole): string {
  const session = JSON.stringify(sessionFor(role));
  return `base64-${Buffer.from(session, "utf8").toString("base64url")}`;
}

export async function signInAs(
  context: BrowserContext,
  role: E2eRole,
): Promise<void> {
  await context.addCookies([
    {
      name: SESSION_COOKIE,
      value: sessionCookieValue(role),
      url: APP_ORIGIN,
      httpOnly: false,
      sameSite: "Lax",
    },
  ]);
}
