# web

Next.js UI. Light mode only; no PWA, service worker, push, analytics, session replay or ad pixels (UX-DR17).

## Browser floor

Chrome / Edge / WebView 111, Safari 16.4, Firefox 128. This is the real floor of the pinned stack (Tailwind 4.3.3, Next 16.4.2); the layout holds at 360 px (design target).

## Tests

- Unit and dependency policy: `npm test -- --run`
- Platform e2e (Chromium, against the production build):
  `npm run build && npx playwright install chromium && npm run e2e`
  It checks no Google Fonts or cross-origin requests, self-hosted font sources, no service worker or manifest, and a 15 px body at 360x800.

## Auth screens (G1 register, G2 verify email, G3 login, G4 forgot password, G5 reset password)

- Copy `.env.example` to `.env.local` and fill `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` (dev project, anon key only), then `npm run dev` and open `/auth/register`.
- Without these variables the build still passes; submitting the form shows the network error alert.
- UI primitives in `components/ui/` come from the shadcn CLI (pinned `radix-ui`); after `shadcn add`, fix the `cn` import to `@/lib/utils` and remove `dark:` and default-palette classes.

## Session, login and email links (story 1.6a)

- The session lives in cookies (`@supabase/ssr`). `proxy.ts` refreshes it and guards `/admin`; `/auth/confirm` verifies `token_hash` links; `/auth/login` is G3; `/admin` is a placeholder. Password reset (G4/G5) is below.
- Owner step, dev project (manual; never run a config push, it can overwrite SMTP): in the dashboard, edit the "Confirm signup" email template link to `{{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=email`. `http://localhost:3000/auth/confirm` must be covered by the Redirect URLs allow-list (`localhost:3000/**` from 1.1; add the prod origin at demo).
- Manual checks (dev, with `web/.env.local`): register and open the link (also on another device) -> "Email đã được xác nhận." -> `/`; log in as the dashboard-granted editor and admin -> `/admin` shows the role; sign out -> `/`; open an old link -> the confirmation-expired alert.
- Mail scanners can consume a GET `verifyOtp` link; the resend control on G3 is the recovery path.

## Password reset (story 1.6b)

- `/auth/forgot-password` is G4 (always answers "Nếu email tồn tại..."; a 60 s client-side cooldown follows every sent status; the server rate limit is the real control); `/auth/reset-password` is G5 (one new-password field, then a global sign-out and G3 with the success notice). `/auth/confirm` handles `type=recovery`; any failure lands on G3 with `?error=reset_link`.
- Owner step, dev project (manual; never run a config push): edit the "Reset Password" email template link to `{{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=recovery`. Confirm the dashboard minimum password length is 8, and note whether "Secure password change" is on.
- Manual checks (dev): G4 with a known and an unknown email shows the same message; open the link -> G5 -> set a password -> G3 notice -> log in with it; reuse the link -> G3 reset-link alert -> G4.
- Mail scanners can consume the GET recovery link; G4 (a new link) is the recovery path.
