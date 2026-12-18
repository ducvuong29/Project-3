"use client";

import { CircleAlert, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/account/confirm-dialog";
import { AlertMessage } from "@/components/auth/alert-message";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { apiFetch, ApiEnvelopeError } from "@/lib/api";
import type { ConversationList, ConversationSummary } from "@/lib/api-types";
import { ROUTES } from "@/lib/auth/strings";
import { historyStatusLabel } from "@/lib/citizen/history";
import { formatDateICT } from "@/lib/format";
import { ACCOUNT, CITIZEN_HISTORY } from "@/lib/strings";

type Load = "loading" | "error" | "ready";

function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiEnvelopeError && error.status === 401;
}

export function HistorySection() {
  const router = useRouter();
  const [load, setLoad] = useState<Load>("loading");
  const [items, setItems] = useState<ConversationSummary[]>([]);
  const [alert, setAlert] = useState<string | null>(null);
  const [deleteAllOpen, setDeleteAllOpen] = useState(false);
  const [target, setTarget] = useState<ConversationSummary | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const openerRef = useRef<HTMLElement | null>(null);
  const alertRef = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const deleteAllTriggerRef = useRef<HTMLButtonElement>(null);
  // Redirect-only lookup; the fetch callback must not follow router identity.
  const routerRef = useRef(router);
  useEffect(() => {
    routerRef.current = router;
  }, [router]);

  const redirectToLogin = useCallback(() => {
    const next = window.location.pathname + window.location.search;
    routerRef.current.push(
      `${ROUTES.login}?reason=expired&next=${encodeURIComponent(next)}`,
    );
  }, []);

  // The return target is unmounted once its row or the whole list is gone;
  // focus then goes to the section heading instead of dropping to body.
  function focusHeadingIfLost(target: HTMLElement | null) {
    requestAnimationFrame(() => {
      if (!target?.isConnected) headingRef.current?.focus();
    });
  }

  const fetchList = useCallback(async () => {
    setLoad("loading");
    try {
      const data = await apiFetch<ConversationList>("/v1/conversations");
      setItems(data.items);
      setLoad("ready");
    } catch (error) {
      if (isUnauthorized(error)) {
        redirectToLogin();
        return;
      }
      setLoad("error");
    }
  }, [redirectToLogin]);

  useEffect(() => {
    void fetchList();
  }, [fetchList]);

  useEffect(() => {
    if (alert) alertRef.current?.focus();
  }, [alert]);

  // `notFoundOk`: a 404 means the target is already gone (per-id delete only).
  async function run(request: () => Promise<void>, notFoundOk = false): Promise<boolean> {
    if (pendingRef.current) return false;
    pendingRef.current = true;
    setPending(true);
    setAlert(null);
    try {
      await request();
      return true;
    } catch (error) {
      if (notFoundOk && error instanceof ApiEnvelopeError && error.status === 404) {
        return true;
      }
      if (isUnauthorized(error)) redirectToLogin();
      throw error;
    } finally {
      pendingRef.current = false;
      setPending(false);
    }
  }

  async function confirmDeleteAll() {
    try {
      const done = await run(() => apiFetch<void>("/v1/conversations", { method: "DELETE" }));
      if (!done) return;
      setItems([]);
      toast.success(ACCOUNT.deleteAllDone);
      focusHeadingIfLost(deleteAllTriggerRef.current);
    } catch (error) {
      if (isUnauthorized(error)) {
        setDeleteAllOpen(false);
        return;
      }
      setAlert(ACCOUNT.deleteAllFailed);
    }
    setDeleteAllOpen(false);
  }

  async function confirmDeleteOne() {
    const row = target;
    if (!row) return;
    try {
      const done = await run(
        () =>
          apiFetch<void>(`/v1/conversations/${row.conversation_id}`, {
            method: "DELETE",
          }),
        true,
      );
      if (done) {
        setItems((previous) =>
          previous.filter((i) => i.conversation_id !== row.conversation_id),
        );
        toast.success(ACCOUNT.deleteOneDone);
        focusHeadingIfLost(openerRef.current);
      }
    } catch (error) {
      if (isUnauthorized(error)) {
        setTarget(null);
        return;
      }
      setAlert(ACCOUNT.deleteOneFailed);
    }
    setTarget(null);
  }

  return (
    <section aria-labelledby="history-heading" className="flex flex-col gap-4 border-t border-border pt-8">
      <h2
        id="history-heading"
        ref={headingRef}
        tabIndex={-1}
        className="text-body font-semibold"
      >
        {CITIZEN_HISTORY.railLabel}
      </h2>
      <p className="text-body-sm">{ACCOUNT.privacy}</p>
      <p className="text-caption text-muted-foreground">{ACCOUNT.logsNote}</p>
      {alert ? <AlertMessage ref={alertRef} message={alert} /> : null}

      {load === "loading" ? (
        <div aria-busy="true" className="flex flex-col gap-2">
          <span role="status" className="sr-only">
            {ACCOUNT.loading}
          </span>
          {["w-full", "w-11/12", "w-3/4"].map((width, index) => (
            <Skeleton key={index} className={`h-4 ${width}`} />
          ))}
        </div>
      ) : null}
      {load === "error" ? (
        <div role="alert" className="flex flex-wrap items-center gap-2 text-body-sm">
          <CircleAlert aria-hidden="true" className="size-4 text-destructive" />
          <span>{ACCOUNT.loadFailed}</span>
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target"
            onClick={() => void fetchList()}
          >
            {ACCOUNT.retry}
          </Button>
        </div>
      ) : null}
      {load === "ready" && items.length === 0 ? (
        <p className="text-body-sm text-muted-foreground">{ACCOUNT.empty}</p>
      ) : null}
      {load === "ready" && items.length > 0 ? (
        <ul className="flex flex-col divide-y divide-border">
          {items.map((item) => {
            const label = historyStatusLabel(item.last_answer_status);
            return (
              <li key={item.conversation_id} className="flex items-center gap-2 py-1">
                <Link
                  href={`${ROUTES.home}?c=${item.conversation_id}`}
                  className="group -mx-2 min-h-touch-target min-w-0 flex-1 rounded-control px-2 py-2 transition-colors hover:bg-primary-tint motion-reduce:transition-none"
                >
                  <span className="line-clamp-2 block text-body-sm break-words text-primary group-hover:underline underline-offset-4">{item.title}</span>
                  <span className="flex flex-wrap gap-x-2 text-caption text-muted-foreground">
                    <span>{formatDateICT(item.updated_at)}</span>
                    {label ? <span>{label}</span> : null}
                  </span>
                </Link>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={ACCOUNT.deleteOneLabel(item.title)}
                  onClick={(event) => {
                    openerRef.current = event.currentTarget;
                    setTarget(item);
                  }}
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              </li>
            );
          })}
        </ul>
      ) : null}

      {load === "ready" && items.length > 0 ? (
        <ConfirmDialog
          open={deleteAllOpen}
          onOpenChange={(next) => {
            if (!pending) setDeleteAllOpen(next);
          }}
          title={ACCOUNT.deleteAllTitle}
          body={ACCOUNT.deleteAllBody}
          actionLabel={ACCOUNT.deleteAllConfirm}
          pending={pending}
          onConfirm={() => void confirmDeleteAll()}
          trigger={
            <Button
              ref={deleteAllTriggerRef}
              type="button"
              variant="outline"
              className="min-h-touch-target self-start text-destructive"
            >
              {ACCOUNT.deleteAll}
            </Button>
          }
        />
      ) : null}
      <ConfirmDialog
        open={target !== null}
        onOpenChange={(next) => {
          if (!next && !pending) setTarget(null);
        }}
        title={
          target ? ACCOUNT.deleteOneTitle(target.title) : ACCOUNT.deleteOneConfirm
        }
        body={ACCOUNT.deleteOneBody}
        actionLabel={ACCOUNT.deleteOneConfirm}
        pending={pending}
        onConfirm={() => void confirmDeleteOne()}
        returnFocus={openerRef}
      />
    </section>
  );
}
