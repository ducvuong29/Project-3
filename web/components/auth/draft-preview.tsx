"use client";

import { Button } from "@/components/ui/button";
import type { Draft } from "@/lib/auth/draft";
import { DRAFT_PREVIEW } from "@/lib/auth/strings";
import { useDomains } from "@/lib/citizen/domains";

// The catalog is the only place the domain value becomes a Vietnamese label;
// until it loads (or if it fails) the line is omitted rather than showing the
// raw storage value. A null domain needs no catalog at all.
function DraftDomain({ value }: { value: string }) {
  const domains = useDomains();
  if (domains.status !== "ready") return null;
  const option = domains.domains.find((domain) => domain.value === value);
  if (!option) return null;
  return (
    <p className="text-caption text-muted-foreground">
      {DRAFT_PREVIEW.domain(option.label)}
    </p>
  );
}

export function DraftPreview({
  draft,
  onDiscard,
}: {
  draft: Draft;
  onDiscard: () => void;
}) {
  return (
    <section
      aria-labelledby="draft-preview-heading"
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface-muted p-3"
    >
      <h2 id="draft-preview-heading" className="text-label">
        {DRAFT_PREVIEW.heading}
      </h2>
      <p className="line-clamp-3 text-body-sm text-foreground">{draft.question}</p>
      {draft.domain === null ? (
        <p className="text-caption text-muted-foreground">
          {DRAFT_PREVIEW.domain(DRAFT_PREVIEW.allDomains)}
        </p>
      ) : (
        <DraftDomain value={draft.domain} />
      )}
      <p className="text-caption text-muted-foreground">{DRAFT_PREVIEW.restoreNote}</p>
      <Button
        type="button"
        variant="link"
        size="sm"
        className="min-h-touch-target self-start -mx-3"
        onClick={onDiscard}
      >
        {DRAFT_PREVIEW.discard}
      </Button>
    </section>
  );
}
