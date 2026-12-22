"use client";

import { CircleAlert, Ellipsis, Search, SquarePen } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { DropdownMenu } from "radix-ui";
import { useEffect, useId, useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/account/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ConversationSummary } from "@/lib/api-types";
import { ROUTES } from "@/lib/auth/strings";
import { formatRelativeDate, historyStatusLabel } from "@/lib/citizen/history";
import type { ConversationListState } from "@/lib/citizen/use-conversation-list";
import { transition } from "@/lib/motion";
import { normalizeSearchText } from "@/lib/search-text";
import { ACCOUNT, CITIZEN_ASK, CITIZEN_HISTORY } from "@/lib/strings";

// Items per load-more step. The list API returns every conversation, so the
// paging is a client-side window.
const PAGE = 20;

// Search is worth its space only once there are enough conversations to scan.
const SEARCH_MIN = 8;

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
  // An answer is streaming: switching conversations would orphan it.
  busy?: boolean;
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
  busy = false,
}: HistoryNavProps) {
  const [shown, setShown] = useState(PAGE);
  const [query, setQuery] = useState("");
  const [target, setTarget] = useState<ConversationSummary | null>(null);
  const [pending, setPending] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const newRef = useRef<HTMLButtonElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const menuButtons = useRef(new Map<string, HTMLElement>());
  const searchId = useId();
  const busyId = useId();

  async function confirmDelete() {
    const row = target;
    if (!row || pending) return;
    setPending(true);
    try {
      await onDelete(row.conversation_id);
      toast.success(ACCOUNT.deleteOneDone);
      onDeleted(row.conversation_id);
      // The row (and its menu button) is gone; focus lands on the visible
      // "new conversation" button.
      requestAnimationFrame(() => (newRef.current ?? headingRef.current)?.focus());
    } catch {
      toast.error(ACCOUNT.deleteOneFailed);
    } finally {
      setPending(false);
      setTarget(null);
    }
  }

  const items = list.status === "ready" ? list.items : [];
  const searchable = items.length >= SEARCH_MIN;

  // A shrinking list must not leave a hidden query filtering the rows.
  useEffect(() => {
    if (!searchable) setQuery("");
  }, [searchable]);

  const needle = searchable ? normalizeSearchText(query) : "";
  const matches = needle
    ? items.filter((item) => normalizeSearchText(item.title).includes(needle))
    : items;
  const noResults = needle !== "" && matches.length === 0;

  function clearSearch() {
    setQuery("");
    setShown(PAGE);
    requestAnimationFrame(() => searchRef.current?.focus());
  }

  return (
    <nav
      aria-label={CITIZEN_HISTORY.railLabel}
      className="flex min-h-0 flex-1 flex-col gap-3"
    >
      {showHeading ? (
        <h2
          ref={headingRef}
          tabIndex={-1}
          className="px-3 text-label text-muted-foreground"
        >
          {CITIZEN_HISTORY.railLabel}
        </h2>
      ) : null}
      <Button
        ref={newRef}
        type="button"
        variant="ghost"
        aria-disabled={busy || undefined}
        aria-describedby={busy ? busyId : undefined}
        className="min-h-touch-target w-full justify-start text-foreground"
        onClick={() => {
          if (busy) return;
          onNew();
          onNavigate?.();
        }}
      >
        <SquarePen aria-hidden="true" />
        {CITIZEN_HISTORY.newConversation}
      </Button>
      {busy ? (
        <p id={busyId} role="status" className="text-caption text-muted-foreground">
          {CITIZEN_ASK.busy}
        </p>
      ) : null}

      {searchable ? (
        <div className="flex flex-col gap-1">
          <label htmlFor={searchId} className="text-caption text-muted-foreground">
            {CITIZEN_HISTORY.searchTitles}
          </label>
          <div className="flex min-h-touch-target items-center gap-2 rounded-control border border-border bg-surface px-3 focus-within:border-primary/60">
            <Search
              className="size-4 shrink-0 text-subtle-foreground"
              aria-hidden="true"
            />
            <input
              ref={searchRef}
              id={searchId}
              type="search"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                setShown(PAGE);
              }}
              className="min-h-touch-target min-w-0 flex-1 rounded-sm bg-surface text-body-sm placeholder:text-subtle-foreground"
            />
          </div>
        </div>
      ) : null}
      {searchable && needle && !noResults ? (
        <p role="status" className="text-caption text-muted-foreground">
          {CITIZEN_HISTORY.matchCount(matches.length)}
        </p>
      ) : null}
      {searchable && noResults ? (
        <div
          role="status"
          className="flex flex-col items-start gap-2 text-body-sm text-muted-foreground"
        >
          <span>{CITIZEN_HISTORY.matchCount(0)}</span>
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target"
            onClick={clearSearch}
          >
            {CITIZEN_HISTORY.clearSearch}
          </Button>
        </div>
      ) : null}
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
          <div className="flex flex-col items-center gap-2 rounded-control border border-dashed border-border px-3 py-6 text-center text-body-sm text-muted-foreground">
            <SquarePen className="size-5" aria-hidden="true" />
            <p>{CITIZEN_HISTORY.empty}</p>
          </div>
        ) : null}
        {matches.length > 0 ? (
          <ul className="flex flex-col gap-0.5">
            <AnimatePresence initial={false}>
              {matches.slice(0, shown).map((item) => {
                const active = item.conversation_id === activeId;
                const label = historyStatusLabel(item.last_answer_status);
                return (
                  <motion.li
                    key={item.conversation_id}
                    layout="position"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1, transition: transition.base }}
                    exit={{ opacity: 0, transition: transition.fast }}
                    className="group/row relative"
                  >
                    {active ? (
                      <motion.span
                        layoutId="history-active"
                        aria-hidden="true"
                        transition={transition.base}
                        className="absolute inset-0 rounded-control bg-primary-tint"
                      />
                    ) : null}
                    <a
                      href={`${ROUTES.home}?c=${item.conversation_id}`}
                      aria-current={active ? "page" : undefined}
                      aria-disabled={busy || undefined}
                      aria-describedby={busy ? busyId : undefined}
                      onClick={(event) => {
                        if (busy) {
                          event.preventDefault();
                          return;
                        }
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
                      className="relative flex min-h-touch-target flex-col justify-center gap-0.5 rounded-control py-2 pr-11 pl-3 transition-colors hover:bg-primary-tint/60 motion-reduce:transition-none aria-[current=page]:hover:bg-transparent aria-disabled:cursor-not-allowed aria-disabled:opacity-60"
                    >
                      <span className="line-clamp-2 text-body-sm break-words text-foreground">
                        {item.title}
                      </span>
                      <span className="flex flex-wrap gap-x-2 text-caption text-subtle-foreground">
                        <span>{formatRelativeDate(item.updated_at)}</span>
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
                          className="absolute top-0 right-0 opacity-0 transition-opacity group-hover/row:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100 pointer-coarse:opacity-100 motion-reduce:transition-none"
                        >
                          <Ellipsis aria-hidden="true" />
                        </Button>
                      </DropdownMenu.Trigger>
                      <DropdownMenu.Portal>
                        <DropdownMenu.Content
                          side="right"
                          align="start"
                          sideOffset={4}
                          collisionPadding={8}
                          className="z-50 min-w-48 animate-dialog-in overflow-hidden rounded-md border border-border bg-surface p-0 shadow-overlay"
                        >
                          <DropdownMenu.Item
                            onSelect={() => {
                              openerRef.current =
                                menuButtons.current.get(item.conversation_id) ?? null;
                              setTarget(item);
                            }}
                            className="flex min-h-touch-target cursor-pointer items-center px-3 text-body-sm text-destructive outline-none data-[highlighted]:bg-destructive-tint"
                          >
                            {CITIZEN_HISTORY.deleteItem}
                          </DropdownMenu.Item>
                        </DropdownMenu.Content>
                      </DropdownMenu.Portal>
                    </DropdownMenu.Root>
                  </motion.li>
                );
              })}
            </AnimatePresence>
          </ul>
        ) : null}
        {matches.length > shown ? (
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
        title={ACCOUNT.deleteOneTitle()}
        preview={target?.title}
        body={ACCOUNT.deleteOneBody}
        actionLabel={ACCOUNT.deleteOneConfirm}
        pending={pending}
        onConfirm={() => void confirmDelete()}
        returnFocus={openerRef}
      />
    </nav>
  );
}
