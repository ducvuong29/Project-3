import type { Metadata } from "next";

import { REGISTER } from "@/lib/auth/strings";

import { RegisterForm } from "./register-form";

export const metadata: Metadata = { title: REGISTER.title };

export default function RegisterPage() {
  return <RegisterForm />;
}
