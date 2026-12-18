import { createServerClient } from "@supabase/ssr";
import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { NextResponse, type NextRequest } from "next/server";

import { roleFromClaims } from "@/lib/auth/landing";
import { ROUTES } from "@/lib/auth/strings";
import { ADMIN_ROUTES } from "@/lib/strings";

// Chunked session cookies end in .0, .1 ...; the PKCE *-code-verifier does not match.
const SESSION_COOKIE = /^sb-.+-auth-token(\.\d+)?$/;

type CookieWrite = {
  name: string;
  value: string;
  options?: Parameters<NextResponse["cookies"]["set"]>[2];
};

export async function proxy(request: NextRequest) {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !anonKey) return NextResponse.next({ request });

  const hadSessionCookie = request.cookies.getAll().some((c) => SESSION_COOKIE.test(c.name));
  let response = NextResponse.next({ request });
  let writes: CookieWrite[] = [];
  let cacheHeaders: Record<string, string> = {};

  const supabase = createServerClient(url, anonKey, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(list, headers) {
        for (const { name, value } of list) request.cookies.set(name, value);
        response = NextResponse.next({ request });
        writes = list;
        cacheHeaders = headers;
        for (const { name, value, options } of list) response.cookies.set(name, value, options);
        for (const [key, value] of Object.entries(headers)) response.headers.set(key, value);
      },
    },
  });

  // Redirects must carry the refreshed cookies and cache headers too.
  const redirect = (path: string) => {
    const res = NextResponse.redirect(new URL(path, request.url));
    for (const { name, value, options } of writes) res.cookies.set(name, value, options);
    for (const [key, value] of Object.entries(cacheHeaders)) res.headers.set(key, value);
    return res;
  };

  let claims: unknown = null;
  try {
    const { data, error } = await supabase.auth.getClaims();
    claims = data?.claims ?? null;
    if (!claims && error && isAuthRetryableFetchError(error)) return response;
  } catch {
    return response; // network failure: let the request through
  }

  const path = request.nextUrl.pathname;
  const inAuth = path === "/auth" || path.startsWith("/auth/");
  const inAdmin = path === "/admin" || path.startsWith("/admin/");
  const inAccount = path === ROUTES.account || path.startsWith(`${ROUTES.account}/`);

  if (!claims) {
    if (hadSessionCookie && !inAuth) {
      // Carry the same-origin path (+ search) so login returns here; the login
      // form re-validates it through safeReturnTo.
      const returnTo = request.nextUrl.pathname + request.nextUrl.search;
      const res = redirect(
        `${ROUTES.login}?reason=expired&next=${encodeURIComponent(returnTo)}`,
      );
      for (const { name } of request.cookies.getAll()) {
        if (SESSION_COOKIE.test(name)) res.cookies.set(name, "", { maxAge: 0, path: "/" });
      }
      return res;
    }
    if (inAdmin) return redirect(ROUTES.login);
    if (inAccount) return redirect(`${ROUTES.login}?next=${encodeURIComponent(ROUTES.account)}`);
    return response;
  }

  if (inAdmin && roleFromClaims(claims) === "user") {
    return redirect(ADMIN_ROUTES.forbidden);
  }
  return response;
}

export const config = {
  matcher: [
    "/((?!_next/|favicon\\.ico$|.*\\.(?:woff2?|ttf|otf|eot|svg|png|jpe?g|gif|webp|ico)$).*)",
  ],
};
