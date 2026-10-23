import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The @theme in globals.css defines custom font-size tokens (text-label, ...).
// Without registering them, tailwind-merge reads them as colors and drops a
// size when a color follows (e.g. "text-caption text-destructive").
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      "font-size": [
        {
          text: [
            "display",
            "title-lg",
            "title-md",
            "title",
            "title-sm",
            "title-xs",
            "body-md",
            "body",
            "body-sm",
            "label",
            "caption",
            "caption-strong",
            "overline",
          ],
        },
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
