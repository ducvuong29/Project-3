import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The @theme in globals.css defines custom font-size tokens (text-label, ...).
// Without registering them, tailwind-merge reads them as colors and drops a
// size when a color follows (e.g. "text-caption text-destructive").
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      rounded: [{ rounded: ["control"] }],
      "font-size": [
        {
          text: [
            "display",
            "title",
            "body",
            "body-sm",
            "label",
            "caption",
          ],
        },
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
