import type { Metadata } from "next";

import { RESET } from "@/lib/auth/strings";

import { ResetPasswordForm } from "./reset-password-form";

export const metadata: Metadata = { title: RESET.title };

export default function ResetPasswordPage() {
  return <ResetPasswordForm />;
}
