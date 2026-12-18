import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthCard } from "@/components/auth/auth-card";
import { LOGIN } from "@/lib/auth/strings";

import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: LOGIN.title };

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <AuthCard>
          <h1 className="text-heading">{LOGIN.title}</h1>
        </AuthCard>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
