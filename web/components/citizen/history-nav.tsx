"use client";

import { CircleAlert, Ellipsis, SquarePen } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/account/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ConversationSummary } from "@/lib/api-types";
import { ApiEnvelopeError } from "@/lib/api";
import { ROUTES } from "@/lib/auth/strings";
import type { ConversationListState } from "@/lib/citizen/use-conversation-list";
import { formatDateICT } from "@/lib/format";
import { ACCOUNT, CITIZEN_HISTORY, TRUST_LEGEND } from "@/lib/strings";

// Items per load-more step. The list API returns every conversation, so the
// paging is a client-side window.
const PAGE = 20;

const STATUS_TONE = { fully: "ok", partial: "warn", refused: "refuse" } as const;

function statusLabel(status: ConversationSummary["last_answer_status"]) {
  if (!status) return null;
  const tone = STATUS_TONE[status];
  return TRUST_LEGEND.rows.find((row) => row.tone === tone)?.label ?? null;
}

type HistoryNavProps = {
  list: ConversationListState;
  // The open conversation (stored or just created); null on a new one.
  activeId: string | null;
  onSelect: (conversationId: string) => void;
  onNew: () => void;
  onRetry: () => void;
  onDelete: (conversationId: string) => Promise<void>;
  // Delete succeeded; the owner leaves the conversation if it was open.
  onDeleted: (conversationId: string) => void;
  // After a selection or "new" inside the drawer; the drawer closes itself.
  onNavigate?: () => void;
  // The drawer shows its own title instead.
  showHeading?: boolean;
};

// The conversation list as a landmark: "new" on top, newest first, the privacy
// line at the foot. The same component fills the desktop rail and the drawer.
export function HistoryNav({
  list,
  activeId,
  onSelect,
  onNew,
  onRetry,
  onDelete,
  onDeleted,
  onNavigate,
  showHeading = true,
}: HistoryNavProps) {
  const [shown, setShown] = useState(PAGE);
  const [target, setTarget] = useState<ConversationSummary | null>(null);
  const [pending, setPending] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const newRef = useRef<HTMLButtonElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const menuButtons = useRef(new Map<string, HTMLElement>());

  async function confirmDelete() {
    const row = target;
    if (!row || pending) return;
    setPending(true);
    try {
      await onDelete(row.conversation_id);
      toast.success(ACCOUNT.deleteOneDone);
      onDeleted(row.conversation_id);
      // The row (and its menu button) is gone; focus lands on the visible
      // "new conversation" button (the heading is for screen readers only).
      requestAnimationFrame(() => (newRef.current ?? headingRef.current)?.focus());
    } catch (error) {
      toast.error(
        error instanceof ApiEnvelopeError ? error.message_vi : ACCOUNT.deleteAllFailed,
      );
    } finally {
      setPending(false);
      setTarget(null);
    }
  }

  const items = list.status === "ready" ? list.items : [];

  return (
    <nav
      aria-label={CITIZEN_HISTORY.railLabel}
      className="flex min-h-0 flex-1 flex-col gap-3"
    >
      {showHeading ? (
        <h2
          ref={headingRef}
          tabIndex={-1}
          className="sr-only"
        >
          {CITIZEN_HISTORY.railLabel}
        </h2>
      ) : null}
      <Button
        ref={newRef}
        type="button"
        variant="outline"
        className="min-h-touch-target w-full justify-start"
        onClick={() => {
          onNew();
          onNavigate?.();
        }}
      >
        <SquarePen aria-hidden="true" />
        {CITIZEN_HISTORY.newConversation}
      </Button>

      <div className="-mx-1 flex min-h-0 flex-1 flex-col overflow-y-auto px-1">
        {list.status === "loading" ? (
          <div aria-busy="true" className="flex flex-col gap-3 py-1">
            <span role="status" className="sr-only">
              {ACCOUNT.loading}
            </span>
            {["w-full", "w-5/6", "w-full", "w-2/3"].map((width, index) => (
              <Skeleton key={index} className={`h-4 ${width}`} />
            ))}
          </div>
        ) : null}
        {list.status === "error" ? (
          <div role="alert" className="flex flex-col items-start gap-2 text-body-sm">
            <span className="flex items-center gap-2">
              <CircleAlert aria-hidden="true" className="size-4 shrink-0 text-destructive" />
              {ACCOUNT.loadFailed}
            </span>
            <Button
              type="button"
              variant="outline"
              className="min-h-touch-target"
              onClick={onRetry}
            >
              {ACCOUNT.retry}
            </Button>
          </div>
        ) : null}
        {list.status === "ready" && items.length === 0 ? (
          <p className="text-body-sm text-muted-foreground">{ACCOUNT.empty}</p>
        ) : null}
        {items.length > 0 ? (
          <ul className="flex flex-col gap-1">
            {items.slice(0, shown).map((item) => {
              const active = item.conversation_id === activeId;
              const label = statusLabel(item.last_answer_status);
              return (
                <li key={item.conversation_id} className="relative">
                  <a
                    href={`${ROUTES.home}?c=${item.conversation_id}`}
                    aria-current={active ? "page" : undefined}
                    onClick={(event) => {
                      // Let the browser handle new-tab clicks.
                      if (
                        event.button !== 0 ||
                        event.metaKey ||
                        event.ctrlKey ||
                        event.shiftKey ||
                        event.altKey
                      ) {
                        return;
                      }
                      event.preventDefault();
                      onSelect(item.conversation_id);
                      onNavigate?.();
                    }}
                    className="flex min-h-touch-target flex-col justify-center gap-0.5 rounded-control border-l-3 border-transparent py-2 pr-11 pl-3 transition-[background-color,border-color] hover:bg-surface-muted motion-reduce:transition-none aria-[current=page]:border-primary aria-[current=page]:bg-primary-tint"
                  >
                    <span className="line-clamp-2 text-body-sm break-words text-foreground">
                      {item.title}
                    </span>
                    <span className="flex flex-wrap gap-x-2 text-caption text-muted-foreground">
                      <span>{formatDateICT(item.updated_at)}</span>
                      {label ? <span>{label}</span> : null}
                    </span>
                  </a>
                  <DropdownMenu.Root>
                    <DropdownMenu.Trigger asChild>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label={CITIZEN_HISTORY.itemMenu(item.title)}
                        ref={(node) => {
                          if (node) menuButtons.current.set(item.conversation_id, node);
                          else menuButtons.current.delete(item.conversation_id);
                        }}
                        className="absolute top-0 right-0"
                      >
                        <Ellipsis aria-hidden="true" />
                      </Button>
                    </DropdownMenu.Trigger>
                    <DropdownMenu.Portal>
                      <DropdownMenu.Content
                        align="end"
                        sideOffset={4}
                        className="z-50 min-w-48 rounded-md border border-border bg-surface p-1 shadow-overlay"
                      >
                        <DropdownMenu.Item
                          onSelect={() => {
                            openerRef.current =
                              menuButtons.current.get(item.conversation_id) ?? null;
                            setTarget(item);
                          }}
                          className="flex min-h-touch-target cursor-pointer items-center rounded-sm px-2 text-body-sm text-destructive data-[highlighted]:bg-accent"
                        >
                          {CITIZEN_HISTORY.deleteItem}
                        </DropdownMenu.Item>
                      </DropdownMenu.Content>
                    </DropdownMenu.Portal>
                  </DropdownMenu.Root>
                </li>
              );
            })}
          </ul>
        ) : null}
        {items.length > shown ? (
          <Button
            type="button"
            variant="ghost"
            className="mt-1 min-h-touch-target self-start"
            onClick={() => setShown((count) => count + PAGE)}
          >
            {CITIZEN_HISTORY.loadMore}
          </Button>
        ) : null}
      </div>

      <p className="text-caption text-muted-foreground">{ACCOUNT.privacy}</p>

      <ConfirmDialog
        open={target !== null}
        onOpenChange={(next) => {
          if (!next && !pending) setTarget(null);
        }}
        title={ACCOUNT.deleteOneTitle}
        body={ACCOUNT.deleteOneBody}
        actionLabel={ACCOUNT.deleteOneConfirm}
        pending={pending}
        onConfirm={() => void confirmDelete()}
        returnFocus={openerRef}
      />
    </nav>
  );
}
