"use client";

import { useEffect, useRef, type ReactNode } from "react";

import { takeLandingFocus } from "@/lib/auth/focus";

// The page h1 is focusable so the post-login redirect can land on it. The
// one-shot flag means an ordinary visit (header menu, back button) leaves
// focus where the person put it.
export function AccountHeading({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (takeLandingFocus()) ref.current?.focus();
  }, []);

  return (
    <h1 ref={ref} tabIndex={-1} className="text-display">
      {children}
    </h1>
  );
}
