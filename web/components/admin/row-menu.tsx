"use client";

import { Ellipsis, ListChecks, Trash2 } from "lucide-react";
import Link from "next/link";
import { DropdownMenu } from "radix-ui";
import { useRef } from "react";

import { Button } from "@/components/ui/button";
import { processingJobHref, type Badge } from "@/lib/admin/documents";
import type { DocumentSummary } from "@/lib/api-types";
import { ADMIN_DOCUMENTS } from "@/lib/strings";
import { cn } from "@/lib/utils";

const ITEM =
  "flex min-h-touch-target cursor-pointer items-center gap-2 px-3 text-body-sm outline-none select-none data-[disabled]:cursor-not-allowed data-[disabled]:text-muted-foreground data-[highlighted]:bg-surface-muted";

// Row overflow menu (Carbon pattern): one trigger at the row end. Delete lives
// here; it is disabled with a stated reason while a job is live. After a delete
// is chosen the menu does not steal focus back, so the confirm dialog keeps it
// and returns it to this trigger when it closes.
export function RowMenu({
  doc,
  processing,
  blockedReason,
  onRequestDelete,
}: {
  doc: DocumentSummary;
  processing: Badge | null;
  blockedReason: string | null;
  onRequestDelete: (doc: DocumentSummary, trigger: HTMLElement) => void;
}) {
  const triggerRef = useRef<HTMLButtonElement>(null);
  const deleteChosen = useRef(false);
  const showProgress =
    Boolean(doc.latest_job_id) && processing !== null && processing.tone !== "ready";

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <Button
          ref={triggerRef}
          type="button"
          variant="ghost"
          size="icon"
          aria-label={ADMIN_DOCUMENTS.rowActions(doc.title_vi)}
          className="shrink-0 text-muted-foreground"
        >
          <Ellipsis aria-hidden="true" className="size-5" />
        </Button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          side="right"
          align="start"
          sideOffset={4}
          collisionPadding={8}
          onCloseAutoFocus={(event) => {
            if (!deleteChosen.current) return;
            deleteChosen.current = false;
            event.preventDefault();
          }}
          className="animate-dialog-in z-50 min-w-56 max-w-72 overflow-hidden rounded-xl border border-border bg-surface p-0 shadow-overlay"
        >
          {showProgress && doc.latest_job_id ? (
            <DropdownMenu.Item asChild className={ITEM}>
              <Link href={processingJobHref(doc.latest_job_id)}>
                <ListChecks aria-hidden="true" className="size-4" />
                {ADMIN_DOCUMENTS.menuViewProgress}
              </Link>
            </DropdownMenu.Item>
          ) : null}
          <DropdownMenu.Item
            disabled={blockedReason !== null}
            className={cn(ITEM, blockedReason === null && "text-destructive data-[highlighted]:bg-destructive-tint")}
            onSelect={() => {
              if (!triggerRef.current) return;
              deleteChosen.current = true;
              onRequestDelete(doc, triggerRef.current);
            }}
          >
            <Trash2 aria-hidden="true" className="size-4" />
            {ADMIN_DOCUMENTS.menuDelete}
          </DropdownMenu.Item>
          {blockedReason ? (
            <p className="px-3 pb-2 text-caption text-muted-foreground">
              {blockedReason}
            </p>
          ) : null}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
