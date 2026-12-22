import type { Ref } from "react";

// The conversation's h1, in the top bar: its first question on one line with an
// ellipsis; the full text is the title attribute and stays in the DOM (and in
// the first bubble). It keeps its focus ring (data-focus-ring) because focus
// lands here after a conversation opens.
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
      data-focus-ring
      title={children}
      className="min-w-0 truncate rounded-sm text-title text-foreground"
    >
      {children}
    </h1>
  );
}
