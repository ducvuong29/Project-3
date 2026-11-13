import type { Metadata } from "next";

import { VERIFY } from "@/lib/auth/strings";

import { VerifyEmailPanel } from "./verify-email-panel";

export const metadata: Metadata = { title: VERIFY.metaTitle };

export default function VerifyEmailPage() {
  return <VerifyEmailPanel />;
}
