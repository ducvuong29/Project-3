"use client";

import { CircleCheck } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

import { AUTH_SHOWCASE } from "@/lib/auth/strings";
import { transition } from "@/lib/motion";

// Demo loop: a question is typed, the answer card appears with a citation chip
// and the trust label, then the cited article slides in. Slow and calm; it
// pauses on hover and shows the final frame under prefers-reduced-motion.
// STEP: 0 typing, 1 answer, 2 source (hold), 3 fading out.
const TYPE_MS = 45;
const HOLD_MS = { 0: 700, 1: 2400, 2: 6000, 3: 500 } as const;
const LAST_STEP = 2;

export function AuthShowcase() {
  const reduced = useReducedMotion() === true;
  const [paused, setPaused] = useState(false);
  const [step, setStep] = useState(0);
  const [typed, setTyped] = useState(0);
  const total = AUTH_SHOWCASE.question.length;

  useEffect(() => {
    if (reduced || paused) return;
    let delay: number;
    let next: () => void;
    if (step === 0 && typed < total) {
      delay = TYPE_MS;
      next = () => setTyped((n) => n + 1);
    } else if (step === 3) {
      delay = HOLD_MS[3];
      next = () => {
        setTyped(0);
        setStep(0);
      };
    } else {
      delay = HOLD_MS[step as 0 | 1 | 2];
      next = () => setStep((s) => s + 1);
    }
    const id = window.setTimeout(next, delay);
    return () => window.clearTimeout(id);
  }, [reduced, paused, step, typed, total]);

  const view = reduced ? { step: LAST_STEP, typed: total } : { step, typed };
  const showAnswer = view.step >= 1 && view.step <= 2;
  const showSource = view.step === 2;
  const fading = view.step === 3;
  const typing = view.step === 0 && view.typed < total;

  return (
    <aside
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      className="relative hidden flex-col items-center justify-center gap-8 overflow-hidden bg-primary-tint p-12 lg:flex"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0">
        <div
          className="absolute inset-0 [mask-image:radial-gradient(ellipse_at_center,#000_30%,transparent_75%)]"
          style={{
            backgroundImage: "radial-gradient(var(--cc-color-primary) 1px, transparent 1.5px)",
            backgroundSize: "20px 20px",
            opacity: 0.25,
          }}
        />
        <motion.div
          className="absolute top-1/2 left-1/2 size-[480px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-surface opacity-60 blur-3xl"
          animate={reduced ? undefined : { scale: [1, 1.12, 1] }}
          transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
        />
      </div>

      <div
        aria-hidden="true"
        className="relative flex w-full max-w-[460px] flex-col gap-4"
        style={{ opacity: fading ? 0 : 1, transition: "opacity 400ms var(--cc-ease-out)" }}
      >
        <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-primary px-4 py-3 text-body text-primary-foreground">
          {AUTH_SHOWCASE.question.slice(0, view.typed)}
          {typing ? <span className="ml-0.5 inline-block h-4 w-px bg-primary-foreground align-middle" /> : null}
          {/* Reserve the final height so the card does not grow while typing. */}
          <span className="invisible block h-0 overflow-hidden">{AUTH_SHOWCASE.question}</span>
        </div>

        <motion.div
          className="overflow-hidden rounded-xl border border-border bg-surface"
          initial={false}
          animate={{ opacity: showAnswer ? 1 : 0, y: showAnswer || reduced ? 0 : 8 }}
          transition={transition.panel}
        >
          <div className="flex items-center gap-2 border-b border-ok/30 bg-ok-tint px-4 py-2 text-body-sm font-semibold text-ok">
            <CircleCheck aria-hidden="true" className="size-4" />
            {AUTH_SHOWCASE.trust}
          </div>
          <p className="px-4 py-3 text-body">
            {AUTH_SHOWCASE.answer}{" "}
            <span
              className={`inline-flex items-center rounded-control border px-2 text-caption font-semibold text-primary transition-colors duration-base ${
                showSource ? "border-primary bg-primary-tint-strong" : "border-border-strong bg-primary-tint"
              }`}
            >
              {AUTH_SHOWCASE.chip}
            </span>
          </p>
        </motion.div>

        <motion.div
          className="rounded-xl border border-primary bg-surface p-4"
          initial={false}
          animate={{
            opacity: showSource ? 1 : 0,
            y: showSource || reduced ? 0 : 24,
            rotateX: showSource || reduced ? 0 : -12,
          }}
          style={{ transformPerspective: 800, transformOrigin: "top" }}
          transition={transition.panel}
        >
          <p className="text-label font-semibold">{AUTH_SHOWCASE.sourceName}</p>
          <p className="mb-3 text-caption text-muted-foreground">{AUTH_SHOWCASE.sourceArticle}</p>
          <p className="legal-quote">{AUTH_SHOWCASE.excerpt}</p>
        </motion.div>
      </div>

      <p className="relative max-w-[460px] text-center text-caption text-muted-foreground">
        {AUTH_SHOWCASE.caption}
      </p>
    </aside>
  );
}
