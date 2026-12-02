"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { apiFetch, ApiEnvelopeError } from "@/lib/api";
import type { ConversationList, ConversationSummary } from "@/lib/api-types";

export type ConversationListState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; items: ConversationSummary[] };

// The signed-in citizen's conversations, newest first, for the history rail.
// `refresh` re-reads quietly (the list stays on screen); `remove` deletes one.
export function useConversationList(enabled: boolean) {
  const [state, setState] = useState<ConversationListState>({
    status: "loading",
  });
  const requestRef = useRef(0);

  const load = useCallback(async (quiet: boolean) => {
    const request = ++requestRef.current;
    if (!quiet) setState({ status: "loading" });
    try {
      const data = await apiFetch<ConversationList>("/v1/conversations");
      if (request === requestRef.current) {
        setState({ status: "ready", items: data.items });
      }
    } catch {
      // A failed quiet refresh keeps the list the citizen is already reading.
      if (request === requestRef.current && !quiet) setState({ status: "error" });
    }
  }, []);

  useEffect(() => {
    if (enabled) void load(false);
  }, [enabled, load]);

  const refresh = useCallback(() => load(true), [load]);
  const retry = useCallback(() => load(false), [load]);

  // A 404 means it is already gone, which is what the caller wanted.
  const remove = useCallback(async (conversationId: string) => {
    try {
      await apiFetch<void>(`/v1/conversations/${conversationId}`, {
        method: "DELETE",
      });
    } catch (error) {
      if (!(error instanceof ApiEnvelopeError && error.status === 404)) throw error;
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
  }, []);

  return { state, refresh, retry, remove };
}
