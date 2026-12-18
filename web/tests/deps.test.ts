import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const pkg = JSON.parse(
  readFileSync(fileURLToPath(new URL("../package.json", import.meta.url)), "utf8"),
) as {
  dependencies: Record<string, string>;
  devDependencies: Record<string, string>;
};

// Adding a runtime dependency is a deliberate decision: edit this list too.
const ALLOWED_DEPENDENCIES = [
  "@supabase/ssr",
  "@supabase/supabase-js",
  "class-variance-authority",
  "clsx",
  "lucide-react",
  "motion",
  "next",
  "radix-ui",
  "react",
  "react-dom",
  "sonner",
  "tailwind-merge",
  "tw-animate-css",
  "vaul",
];

// UX-DR17: no PWA, push, analytics, session replay or ad packages.
const DENIED =
  /next-pwa|workbox|@vercel\/analytics|posthog|@sentry\/replay|hotjar|gtag|mixpanel|segment|firebase\/messaging|onesignal/i;

type Pkg = typeof pkg;

const unlisted = (p: Pkg) =>
  Object.keys(p.dependencies).filter((name) => !ALLOWED_DEPENDENCIES.includes(name));
const missing = (p: Pkg) =>
  ALLOWED_DEPENDENCIES.filter((name) => !(name in p.dependencies));
const denied = (p: Pkg) =>
  [...Object.keys(p.dependencies), ...Object.keys(p.devDependencies)].filter((name) =>
    DENIED.test(name),
  );

describe("dependency policy", () => {
  it("dependencies equal the allowlist", () => {
    expect(unlisted(pkg)).toEqual([]);
    expect(missing(pkg)).toEqual([]);
  });

  it("no denied package in dependencies or devDependencies", () => {
    expect(denied(pkg)).toEqual([]);
  });

  it("names an unlisted runtime dependency", () => {
    const extra = { ...pkg, dependencies: { ...pkg.dependencies, axios: "1.0.0" } };
    expect(unlisted(extra)).toEqual(["axios"]);
  });

  it("flags a denied package even in devDependencies", () => {
    const bad = {
      ...pkg,
      devDependencies: { ...pkg.devDependencies, "@vercel/analytics": "1.0.0" },
    };
    expect(denied(bad)).toEqual(["@vercel/analytics"]);
  });
});
