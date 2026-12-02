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
  // The conversation to open (URL, history rail); null is an empty home.
  conversationId: string | null;
  onLoaded: (conversationId: string, drafts: TurnDraft[]) => void;
  onUnauthorized: () => void;
};

// Loads the named conversation whenever the id changes, with a manual retry.
// Every failure leaves the home usable: the caller offers retry or a new
// conversation.
export function useReopen({
  conversationId,
  onLoaded,
  onUnauthorized,
}: UseReopenOptions) {
  // The outcome belongs to one id. Changing the id drops it during render, so
  // there is no frame of stale content: a new id reads "loading", none "idle".
  const [outcome, setOutcome] = useState<ReopenState | null>(null);
  const [outcomeFor, setOutcomeFor] = useState(conversationId);
  const [attempt, setAttempt] = useState(0);
  if (outcomeFor !== conversationId) {
    setOutcomeFor(conversationId);
    setOutcome(null);
  }
  const state: ReopenState = !conversationId
    ? { status: "idle" }
    : (outcome ?? { status: "loading" });
  const loadedRef = useRef(onLoaded);
  loadedRef.current = onLoaded;
  const unauthorizedRef = useRef(onUnauthorized);
  unauthorizedRef.current = onUnauthorized;

  useEffect(() => {
    if (!conversationId) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const stored = await loadConversation(conversationId, controller.signal);
        if (controller.signal.aborted) return;
        loadedRef.current(conversationId, stored.drafts);
        setOutcome({ status: "ready", truncated: stored.truncated });
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiEnvelopeError && error.status === 401) {
          unauthorizedRef.current();
        } else if (
          error instanceof ApiEnvelopeError &&
          (error.status === 404 || error.status === 403)
        ) {
          setOutcome({ status: "notfound" });
        } else {
          setOutcome({ status: "error" });
        }
      }
    })();
    return () => controller.abort();
  }, [conversationId, attempt]);

  function retry() {
    setOutcome(null);
    setAttempt((count) => count + 1);
  }

  return { state, retry };
}
