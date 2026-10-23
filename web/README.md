# web

Next.js UI. Light mode only; no PWA, service worker, push, analytics, session replay or ad pixels (UX-DR17).

## Browser floor

Chrome / Edge / WebView 111, Safari 16.4, Firefox 128. This is the real floor of the pinned stack (Tailwind 4.3.3, Next 16.4.2); the layout holds at 360 px (design target).

## Tests

- Unit and dependency policy: `npm test -- --run`
- Platform e2e (Chromium, against the production build):
  `npm run build && npx playwright install chromium && npm run e2e`
  It checks no Google Fonts or cross-origin requests, self-hosted font sources, no service worker or manifest, and a 15 px body at 360x800.

## Auth screens (G1 register, G2 verify email)

- Copy `.env.example` to `.env.local` and fill `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` (dev project, anon key only), then `npm run dev` and open `/auth/register`.
- Without these variables the build still passes; submitting the form shows the network error alert.
- The confirmation link redirects to `/auth/login`, which returns 404 until story 1.6.
- UI primitives in `components/ui/` come from the shadcn CLI (pinned `radix-ui`); after `shadcn add`, fix the `cn` import to `@/lib/utils` and remove `dark:` and default-palette classes.
