// Shared Motion presets. Mirror the CSS tokens in app/globals.css
// (--cc-duration-*, --cc-ease-out). Import from "motion/react" in components.
// Reduced motion: <MotionProvider> (MotionConfig reducedMotion="user") already
// removes transform/layout animation app-wide; useMotionSafe() is for code that
// must branch itself (e.g. choosing between x and opacity-only variants).
import { useReducedMotion, type Transition, type Variants } from "motion/react"

export const duration = { fast: 0.12, base: 0.2, panel: 0.24, dialog: 0.16 } as const

export const easeOut = [0.23, 1, 0.32, 1] as const
export const easeInOut = [0.77, 0, 0.175, 1] as const

export const transition = {
  fast: { duration: duration.fast, ease: easeOut },
  base: { duration: duration.base, ease: easeOut },
  panel: { duration: duration.panel, ease: easeOut },
  dialog: { duration: duration.dialog, ease: easeOut },
} satisfies Record<string, Transition>

/** Fade in and rise 8px (new content). Use initial="hidden" animate="visible". */
export const enterRise: Variants = {
  hidden: { opacity: 0, y: 8 },
  visible: { opacity: 1, y: 0, transition: transition.base },
}

/** Login <-> register switch: AnimatePresence mode="wait", initial="enter" animate="center" exit="exit". */
export const formSwitch: Variants = {
  enter: { opacity: 0, y: 8 },
  center: { opacity: 1, y: 0, transition: transition.base },
  exit: { opacity: 0, y: -8, transition: { duration: duration.fast, ease: easeOut } },
}

/** Source panel from the right (desktop). */
export const panelRight: Variants = {
  hidden: { opacity: 0, x: 24 },
  visible: { opacity: 1, x: 0, transition: transition.panel },
  exit: { opacity: 0, x: 24, transition: transition.fast },
}

/** Dialog: scale 0.97 and fade. */
export const dialogPop: Variants = {
  hidden: { opacity: 0, scale: 0.97 },
  visible: { opacity: 1, scale: 1, transition: transition.dialog },
  exit: { opacity: 0, scale: 0.97, transition: transition.fast },
}

/** True when the user asked for reduced motion: use opacity-only variants. */
export function useMotionSafe(): { reduced: boolean } {
  return { reduced: useReducedMotion() === true }
}
