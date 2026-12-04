import type { Ref } from "react";

// The conversation's h1: its first question, clamped to two lines. The clamp is
// visual only; the full text stays in the DOM (and in the first bubble below).
export function ConversationHeading({
  headingRef,
  children,
}: {
  headingRef: Ref<HTMLHeadingElement>;
  children: string;
}) {
  return (
    <h1
      ref={headingRef}
      tabIndex={-1}
      className="line-clamp-2 min-w-0 flex-1 text-display break-words text-foreground"
    >
      {children}
    </h1>
  );
}
