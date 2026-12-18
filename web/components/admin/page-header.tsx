import type { ReactNode, Ref } from "react";

// One header for every admin screen: title and description on the left, the
// screen's action on the right (wraps below on narrow screens).
export function AdminPageHeader({
  title,
  description,
  action,
  headingRef,
}: {
  title: string;
  description: ReactNode;
  action?: ReactNode;
  headingRef?: Ref<HTMLHeadingElement>;
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
      <div className="flex min-w-0 flex-col gap-2">
        <h1 ref={headingRef} tabIndex={-1} className="text-heading outline-none">
          {title}
        </h1>
        <p className="max-w-reading text-body text-pretty text-muted-foreground">
          {description}
        </p>
      </div>
      {action ? <div className="flex shrink-0 items-center gap-2">{action}</div> : null}
    </header>
  );
}
