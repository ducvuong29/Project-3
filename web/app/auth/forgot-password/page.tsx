import type { Metadata } from "next";

import { FORGOT } from "@/lib/auth/strings";

import { ForgotPasswordForm } from "./forgot-password-form";

export const metadata: Metadata = { title: FORGOT.title };

export default function ForgotPasswordPage() {
  return <ForgotPasswordForm />;
}
