"use client";

import { motion } from "motion/react";
import type { ReactNode } from "react";

import { formSwitch } from "@/lib/motion";

// A template remounts on every navigation, so each auth screen fades in and
// rises 8px while the layout shell (brand, illustration) stays put. Next
// unmounts the old screen at once, so there is no exit animation. Reduced
// motion: <MotionProvider> drops the transform and leaves the fade.
export default function AuthTemplate({ children }: { children: ReactNode }) {
  return (
    <motion.div variants={formSwitch} initial="enter" animate="center">
      {children}
    </motion.div>
  );
}
