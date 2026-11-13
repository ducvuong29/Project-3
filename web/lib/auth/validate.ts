import { FORGOT, LOGIN, REGISTER_ERRORS, RESET_ERRORS } from "@/lib/auth/strings";

export type SignUpField = "email" | "password" | "confirm";
export type SignUpIssue = { field: SignUpField; message: string };

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
export const MIN_PASSWORD_LENGTH = 8;

export function normalizeEmail(value: string): string {
  return value.trim().toLowerCase();
}

export function isValidEmail(value: string): boolean {
  return EMAIL_PATTERN.test(normalizeEmail(value));
}

export type LoginField = "email" | "password";
export type LoginIssue = { field: LoginField; message: string };

export function validateLogin(input: { email: string; password: string }): LoginIssue[] {
  const issues: LoginIssue[] = [];
  if (!isValidEmail(input.email)) {
    issues.push({ field: "email", message: REGISTER_ERRORS.email });
  }
  if (input.password === "") {
    issues.push({ field: "password", message: LOGIN.passwordRequired });
  }
  return issues;
}

// G4: the only field is the email. Empty gets its own message.
export function validateForgot(input: { email: string }): string | null {
  if (normalizeEmail(input.email) === "") return FORGOT.emailRequired;
  return isValidEmail(input.email) ? null : REGISTER_ERRORS.email;
}

// G5: the only field is the new password.
export function validateReset(input: { password: string }): string | null {
  return [...input.password].length >= MIN_PASSWORD_LENGTH ? null : RESET_ERRORS.short;
}

// Returns every issue in field order; the caller focuses the first one.
export function validateSignUp(input: {
  email: string;
  password: string;
  confirm: string;
}): SignUpIssue[] {
  const issues: SignUpIssue[] = [];
  if (!isValidEmail(input.email)) {
    issues.push({ field: "email", message: REGISTER_ERRORS.email });
  }
  const passwordValid = [...input.password].length >= MIN_PASSWORD_LENGTH;
  if (!passwordValid) {
    issues.push({ field: "password", message: REGISTER_ERRORS.password });
  } else if (input.confirm !== input.password) {
    issues.push({ field: "confirm", message: REGISTER_ERRORS.confirm });
  }
  return issues;
}
