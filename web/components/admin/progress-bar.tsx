"use client";

import { motion, useReducedMotion } from "motion/react";

import { easeOut } from "@/lib/motion";

// Determinate when `value` (0-100) is real data; indeterminate (no aria-valuenow)
// when the system only reports a state. Transform-only animation; under reduced
// motion the determinate fill jumps and the indeterminate bar is a static tint.
export function ProgressBar({
  value,
  label,
  valueText,
}: {
  value: number | null;
  label: string;
  valueText?: string;
}) {
  const reduced = useReducedMotion() === true;
  const clamped = value === null ? null : Math.max(0, Math.min(100, value));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped === null ? undefined : Math.round(clamped)}
      aria-valuetext={valueText}
      className="relative h-2 w-full overflow-hidden rounded-full bg-surface-muted"
    >
      {clamped === null ? (
        reduced ? (
          <div className="h-full w-full bg-primary-tint-strong" />
        ) : (
          <motion.div
            className="absolute inset-y-0 left-0 w-1/3 rounded-full bg-primary"
            initial={{ x: "-100%" }}
            animate={{ x: "300%" }}
            transition={{
              duration: 1.4,
              ease: easeOut,
              repeat: Infinity,
              repeatDelay: 0.2,
            }}
          />
        )
      ) : (
        <motion.div
          className="h-full origin-left rounded-full bg-primary"
          initial={false}
          animate={{ scaleX: clamped / 100 }}
          transition={{ duration: 0.4, ease: easeOut }}
        />
      )}
    </div>
  );
}
