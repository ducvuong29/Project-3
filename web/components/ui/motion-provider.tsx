"use client"

import type { ReactNode } from "react"
import { MotionConfig } from "motion/react"

// reducedMotion="user": with the OS setting on, Motion drops transform and
// layout animation and keeps opacity. Mounted once in app/layout.tsx.
export function MotionProvider({ children }: { children: ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>
}
