"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { apiFetch, ApiEnvelopeError } from "@/lib/api";
import type { ConversationList, ConversationSummary } from "@/lib/api-types";
import { ROUTES } from "@/lib/auth/strings";

export type ConversationListState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; items: ConversationSummary[] };

// The signed-in citizen's conversations, newest first, for the history rail.
// `refresh` re-reads quietly (the list stays on screen); `remove` deletes one.
export function useConversationList(enabled: boolean) {
  const router = useRouter();
  const [state, setState] = useState<ConversationListState>({
    status: "loading",
  });
  const requestRef = useRef(0);
  // Redirect-only lookup: keeping the router in a ref means a test double that
  // returns a fresh router object each render cannot change the fetch callback.
  const routerRef = useRef(router);
  useEffect(() => {
    routerRef.current = router;
  }, [router]);

  // An expired session goes back to login with the current URL so the
  // conversation (and any held draft, untouched) survives the round trip.
  const redirectToLogin = useCallback(() => {
    const next = window.location.pathname + window.location.search;
    routerRef.current.push(
      `${ROUTES.login}?reason=expired&next=${encodeURIComponent(next)}`,
    );
  }, []);

  const load = useCallback(
    async (quiet: boolean) => {
      const request = ++requestRef.current;
      if (!quiet) setState({ status: "loading" });
      try {
        const data = await apiFetch<ConversationList>("/v1/conversations");
        if (request === requestRef.current) {
          setState({ status: "ready", items: data.items });
        }
      } catch (error) {
        if (request !== requestRef.current) return;
        if (error instanceof ApiEnvelopeError && error.status === 401) {
          redirectToLogin();
          return;
        }
        // A failed quiet refresh keeps the list the citizen is already reading.
        if (!quiet) setState({ status: "error" });
      }
    },
    [redirectToLogin],
  );

  useEffect(() => {
    if (enabled) void load(false);
  }, [enabled, load]);

  const refresh = useCallback(() => load(true), [load]);
  const retry = useCallback(() => load(false), [load]);

  // A 404 means it is already gone, which is what the caller wanted.
  const remove = useCallback(
    async (conversationId: string) => {
      try {
        await apiFetch<void>(`/v1/conversations/${conversationId}`, {
          method: "DELETE",
        });
      } catch (error) {
        if (error instanceof ApiEnvelopeError && error.status === 404) {
          // Already gone: the caller's goal is met.
        } else {
          if (error instanceof ApiEnvelopeError && error.status === 401) {
            redirectToLogin();
          }
          throw error;
        }
      }
      setState((current) =>
        current.status === "ready"
          ? {
              status: "ready",
              items: current.items.filter(
                (item) => item.conversation_id !== conversationId,
              ),
            }
          : current,
      );
    },
    [redirectToLogin],
  );

  return { state, refresh, retry, remove };
}
