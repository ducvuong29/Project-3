"use client";

import { useEffect, useRef, useState } from "react";

import type {
  AskEvent,
  AskEventClaim,
  AskEventFinal,
  AskEventGap,
  AskEventParts,
  RetrievedArticle,
} from "@/lib/api-types";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { ask, AskUnauthorizedError } from "@/lib/sse";
import { trustVariant, type TrustVariant } from "@/lib/citizen/answer";
import { CITIZEN_ASK } from "@/lib/strings";

export type AnswerData = {
  variant: TrustVariant;
  label: string;
  text: string;
  claims: AskEventClaim[];
  gaps: AskEventGap[];
  parts: AskEventParts["parts"];
  final: AskEventFinal;
};

// A terminal replaces the wait block in the thread. A valid final becomes an
// answer card; error, clarify, null status and invalid labels stay neutral
// placeholders until Story 3.11b.
export type AskTurn =
  | { id: number; kind: "user"; text: string }
  | ({ id: number; kind: "answer" } & AnswerData)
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

// One in-flight ask, an in-memory thread and the two visible phases. Parts,
// claim and gap events are buffered per turn and rendered at the final.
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
  const partsRef = useRef<AskEventParts["parts"]>([]);
  const claimsRef = useRef<AskEventClaim[]>([]);
  const gapsRef = useRef<AskEventGap[]>([]);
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
      case "parts":
        partsRef.current = event.parts;
        return;
      case "claim":
        claimsRef.current = [...claimsRef.current, event];
        return;
      case "gap":
        gapsRef.current = [...gapsRef.current, event];
        return;
      case "final": {
        const id = nextId();
        const matched =
          event.answer_status === null
            ? null
            : trustVariant(event.trust_summary.label);
        if (event.answer_status !== null && !matched) {
          console.error(
            "ask contract: final label is not a registry trust label",
          );
        }
        if (matched) {
          const answer: AskTurn = {
            id,
            kind: "answer",
            variant: matched.variant,
            label: matched.label,
            text: event.trust_summary.text,
            claims: claimsRef.current,
            gaps: gapsRef.current,
            parts: partsRef.current,
            final: event,
          };
          setTurns((previous) => [...previous, answer]);
          finishTurn();
          announce(CITIZEN_ASK.announceReady(matched.label));
          return;
        }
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
        // meta and debug were validated, then ignored.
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
    partsRef.current = [];
    claimsRef.current = [];
    gapsRef.current = [];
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
