"use client";

import { useEffect, useRef, useState } from "react";

import { ApiEnvelopeError } from "@/lib/api";
import { loadConversation } from "@/lib/citizen/history";
import type { TurnDraft } from "@/lib/citizen/use-ask";

export type ReopenState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ready"; truncated: boolean }
  | { status: "notfound" }
  | { status: "error" };

type UseReopenOptions = {
  // The id from the URL on first render; null starts an empty home.
  conversationId: string | null;
  onLoaded: (conversationId: string, drafts: TurnDraft[]) => void;
  onUnauthorized: () => void;
};

// Loads the conversation named by the URL once, with a manual retry. Every
// failure leaves the home usable: the caller offers retry or a new conversation.
export function useReopen({
  conversationId,
  onLoaded,
  onUnauthorized,
}: UseReopenOptions) {
  const [state, setState] = useState<ReopenState>(
    conversationId ? { status: "loading" } : { status: "idle" },
  );
  const [attempt, setAttempt] = useState(0);
  const [active, setActive] = useState(true);
  const loadedRef = useRef(onLoaded);
  loadedRef.current = onLoaded;
  const unauthorizedRef = useRef(onUnauthorized);
  unauthorizedRef.current = onUnauthorized;

  useEffect(() => {
    if (!conversationId || !active) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const stored = await loadConversation(conversationId, controller.signal);
        if (controller.signal.aborted) return;
        loadedRef.current(conversationId, stored.drafts);
        setState({ status: "ready", truncated: stored.truncated });
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiEnvelopeError && error.status === 401) {
          unauthorizedRef.current();
        } else if (
          error instanceof ApiEnvelopeError &&
          (error.status === 404 || error.status === 403)
        ) {
          setState({ status: "notfound" });
        } else {
          setState({ status: "error" });
        }
      }
    })();
    return () => controller.abort();
  }, [conversationId, active, attempt]);

  function retry() {
    setState({ status: "loading" });
    setAttempt((count) => count + 1);
  }

  // Leaves the reopen flow (new conversation): the thread belongs to the ask hook again.
  function dismiss() {
    setActive(false);
    setState({ status: "idle" });
  }

  return { state, retry, dismiss };
}
