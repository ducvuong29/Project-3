import { Scale } from "lucide-react";

// Scales of justice: the one legal glyph people recognize at 24px. Decorative
// everywhere (the brand name is always adjacent), so it stays aria-hidden.
export function BrandMark({ className }: { className: string }) {
  return (
    <Scale
      aria-hidden="true"
      strokeWidth={2.1}
      className={`shrink-0 text-primary ${className}`}
    />
  );
}
