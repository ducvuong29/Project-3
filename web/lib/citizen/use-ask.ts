"use client";

import { useEffect, useRef, useState } from "react";

import type { AskEvent, RetrievedArticle } from "@/lib/api-types";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { ask, AskUnauthorizedError } from "@/lib/sse";
import { CITIZEN_ASK } from "@/lib/strings";

// A terminal replaces the wait block in the thread. Until Story 3.11 the
// final outcome is a neutral placeholder: emoji + label + backend text.
export type AskTurn =
  | { id: number; kind: "user"; text: string }
  | { id: number; kind: "final"; emoji: string; label: string; text: string }
  | { id: number; kind: "message"; text: string };

export type AskAnnouncement = { id: number; text: string };

type UseAskOptions = {
  onUnauthorized: (question: string, domain: string | null) => void;
};

export type AskController = {
  turns: AskTurn[];
  busy: boolean;
  phase: 0 | 1;
  retrieved: RetrievedArticle[];
  status: string | null;
  announcement: AskAnnouncement | null;
  announceBusy: () => void;
  submit: (
    question: string,
    domain: string | null,
    onOpen: () => void,
  ) => void;
};

function isAbort(error: unknown, signal: AbortSignal): boolean {
  return (
    signal.aborted ||
    (typeof error === "object" &&
      error !== null &&
      "name" in error &&
      (error as { name?: unknown }).name === "AbortError")
  );
}

// One in-flight ask, an in-memory thread and the two visible phases. Claim and
// gap events are validated by sse.ts and intentionally ignored until 3.11.
export function useAsk({ onUnauthorized }: UseAskOptions): AskController {
  const [turns, setTurns] = useState<AskTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<0 | 1>(0);
  const [retrieved, setRetrieved] = useState<RetrievedArticle[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState<AskAnnouncement | null>(
    null,
  );

  const busyRef = useRef(false);
  const mountedRef = useRef(true);
  const abortRef = useRef<AbortController | null>(null);
  const idRef = useRef(0);
  const announcementRef = useRef(0);
  const unauthorizedRef = useRef(onUnauthorized);
  unauthorizedRef.current = onUnauthorized;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      abortRef.current?.abort();
    };
  }, []);

  function nextId(): number {
    idRef.current += 1;
    return idRef.current;
  }

  function announce(text: string) {
    announcementRef.current += 1;
    setAnnouncement({ id: announcementRef.current, text });
  }

  function announceBusy() {
    announce(CITIZEN_ASK.busy);
  }

  function finishTurn() {
    busyRef.current = false;
    setBusy(false);
  }

  function handleEvent(event: AskEvent) {
    switch (event.type) {
      case "status":
        setPhase(event.step === "check" ? 1 : 0);
        return;
      case "retrieved":
        setRetrieved(event.articles);
        return;
      case "final": {
        const id = nextId();
        setTurns((previous) => [
          ...previous,
          {
            id,
            kind: "final",
            emoji: event.trust_summary.emoji,
            label: event.trust_summary.label,
            text: event.trust_summary.text,
          },
        ]);
        finishTurn();
        announce(CITIZEN_ASK.announceReady(event.trust_summary.label));
        return;
      }
      case "error": {
        const id = nextId();
        setTurns((previous) => [
          ...previous,
          { id, kind: "message", text: event.message_vi },
        ]);
        finishTurn();
        announce(CITIZEN_ASK.announceFailure);
        return;
      }
      case "clarify": {
        const id = nextId();
        setTurns((previous) => [
          ...previous,
          { id, kind: "message", text: event.question_vi },
        ]);
        finishTurn();
        return;
      }
      default:
        // meta, parts, claim, gap and debug were validated, then ignored.
        return;
    }
  }

  function submit(
    question: string,
    domain: string | null,
    onOpen: () => void,
  ) {
    if (busyRef.current) {
      announce(CITIZEN_ASK.busy);
      return;
    }
    busyRef.current = true;
    setBusy(true);
    setStatus(null);
    setPhase(0);
    setRetrieved([]);
    const controller = new AbortController();
    abortRef.current = controller;
    let opened = false;

    void (async () => {
      try {
        await ask(
          { question, domain, history: [] },
          {
            signal: controller.signal,
            onOpen: () => {
              opened = true;
              if (!mountedRef.current) return;
              const id = nextId();
              setTurns((previous) => [
                ...previous,
                { id, kind: "user", text: question },
              ]);
              onOpen();
            },
            onEvent: (event) => {
              if (!mountedRef.current) return;
              handleEvent(event);
            },
          },
        );
      } catch (error) {
        if (!mountedRef.current || isAbort(error, controller.signal)) return;
        if (error instanceof AskUnauthorizedError) {
          unauthorizedRef.current(question, domain);
          return;
        }
        if (opened) {
          // The stream was open: the turn exists, so its wait block becomes a
          // failure placeholder.
          const text =
            error instanceof ApiNetworkError
              ? CITIZEN_ASK.offline
              : CITIZEN_ASK.announceFailure;
          const id = nextId();
          setTurns((previous) => [
            ...previous,
            { id, kind: "message", text },
          ]);
          announce(CITIZEN_ASK.announceFailure);
          return;
        }
        if (error instanceof ApiNetworkError) {
          setStatus(CITIZEN_ASK.offline);
        } else if (error instanceof ApiEnvelopeError) {
          setStatus(error.message_vi);
        } else {
          setStatus(CITIZEN_ASK.sendFailed);
        }
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          busyRef.current = false;
          if (mountedRef.current) setBusy(false);
        }
      }
    })();
  }

  return {
    turns,
    busy,
    phase,
    retrieved,
    status,
    announcement,
    announceBusy,
    submit,
  };
}
