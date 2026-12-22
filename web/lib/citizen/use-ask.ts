"use client";

import { useEffect, useRef, useState } from "react";

import type {
  AskEvent,
  AskEventClaim,
  AskEventFinal,
  AskEventGap,
  AskEventParts,
  ErrorCode,
  RetrievedArticle,
} from "@/lib/api-types";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { ask, AskUnauthorizedError } from "@/lib/sse";
import {
  trustVariant,
  type DisplayClaim,
  type DisplayGap,
  type TrustVariant,
} from "@/lib/citizen/answer";
import { CITIZEN_ASK } from "@/lib/strings";

// What a stored answer remembers about its own run (story 3.15b); live answers
// have none.
export type AnswerReplay = {
  // The question this answer replied to, for "Hỏi lại với dữ liệu mới".
  question: string;
  answeredAt: string;
  corpusAsOf: string | null;
};

export type AnswerData = {
  variant: TrustVariant;
  label: string;
  text: string;
  claims: DisplayClaim[];
  gaps: DisplayGap[];
  parts: AskEventParts["parts"];
  replay?: AnswerReplay;
  // The terminal fields the card reads; a stored message has no more than this.
  final: Pick<
    AskEventFinal,
    "status_counts" | "suggestions" | "interpretation" | "documents_searched" | "follow_ups"
  >;
};

// A terminal replaces the wait block in the thread. A valid final becomes an
// answer card; a non-Vietnamese final (or clarify) becomes a plain text turn;
// every failure source becomes a neutral failure turn that remembers its
// question and domain so "Thử lại" can re-ask into the same slot.
export type AskTurn =
  | { id: number; kind: "user"; text: string }
  | ({ id: number; kind: "answer" } & AnswerData)
  | { id: number; kind: "text"; text: string }
  | {
      id: number;
      kind: "failure";
      cause: ErrorCode | null;
      question: string;
      domain: string | null;
      // Loaded from history: shown, but not announced as a new alert.
      restored?: boolean;
    };

// A turn before it gets its in-thread id (a reopened conversation).
export type TurnDraft = AskTurn extends infer T
  ? T extends unknown
    ? Omit<T, "id">
    : never
  : never;

export type AskAnnouncement = { id: number; text: string };

type UseAskOptions = {
  onUnauthorized: (
    question: string,
    domain: string | null,
    isRetry: boolean,
  ) => void;
};

export type AskController = {
  turns: AskTurn[];
  // Server-minted id of the active conversation; null until the first answer
  // (or a reopen) so the URL can follow it.
  conversationId: string | null;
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
  // Re-asks the question stored on the last turn when it is a failure turn.
  retry: (onOpen: () => void) => void;
  // Appends the question and a fixed reply without calling the API (small talk);
  // false (and the busy announcement) while an ask is in flight.
  reply: (question: string, text: string) => boolean;
  // Replaces the thread with a stored conversation and continues it.
  hydrate: (conversationId: string, drafts: TurnDraft[]) => void;
  // Drops the thread and the conversation id; an in-flight ask is abandoned.
  // `announce: false` when another opening (a stored conversation) announces next.
  reset: (announce?: boolean) => void;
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
  // Server-minted id of the active conversation. The ref feeds the next ask;
  // the state lets the page reflect it in the URL.
  const conversationIdRef = useRef<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const partsRef = useRef<AskEventParts["parts"]>([]);
  const claimsRef = useRef<AskEventClaim[]>([]);
  const gapsRef = useRef<AskEventGap[]>([]);
  const announcementRef = useRef(0);
  const askRef = useRef<{ question: string; domain: string | null }>({
    question: "",
    domain: null,
  });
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

  function adoptConversation(id: string | null) {
    conversationIdRef.current = id;
    setConversationId(id);
  }

  function finishTurn() {
    busyRef.current = false;
    setBusy(false);
  }

  function failTurn(cause: ErrorCode | null) {
    const id = nextId();
    const { question, domain } = askRef.current;
    setTurns((previous) => [
      ...previous,
      { id, kind: "failure", cause, question, domain },
    ]);
    finishTurn();
    announce(CITIZEN_ASK.announceFailure);
  }

  function handleEvent(event: AskEvent) {
    switch (event.type) {
      case "status":
        setPhase(event.step === "generate" || event.step === "check" ? 1 : 0);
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
        if (event.answer_status === null) {
          // Non-Vietnamese (or otherwise unsupported) question: the backend's
          // message is the whole answer.
          if (event.message_vi?.trim()) {
            const id = nextId();
            const text = event.message_vi;
            setTurns((previous) => [...previous, { id, kind: "text", text }]);
            finishTurn();
            announce(text);
            return;
          }
          console.error("ask contract: null-status final has no message_vi");
          failTurn(null);
          return;
        }
        const matched = trustVariant(event.trust_summary.label);
        if (!matched) {
          console.error(
            "ask contract: final label is not a registry trust label",
          );
          failTurn(null);
          return;
        }
        const id = nextId();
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
      case "error":
        // Only the code is used; backend text and `retryable` are ignored.
        failTurn(event.code);
        return;
      case "clarify": {
        const id = nextId();
        setTurns((previous) => [
          ...previous,
          { id, kind: "text", text: event.question_vi },
        ]);
        finishTurn();
        return;
      }
      case "meta":
        if (conversationIdRef.current === null && event.conversation_id) {
          adoptConversation(event.conversation_id);
        }
        return;
      default:
        // debug was validated, then ignored.
        return;
    }
  }

  // `retryOf` is the failure turn being re-asked: no new user bubble, and the
  // failure turn is removed when the stream opens.
  function run(
    question: string,
    domain: string | null,
    onOpen: () => void,
    retryOf: number | null,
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
    askRef.current = { question, domain };
    const controller = new AbortController();
    abortRef.current = controller;
    let opened = false;

    void (async () => {
      try {
        await ask(
          {
            question,
            domain,
            history: [],
            ...(conversationIdRef.current
              ? { conversation_id: conversationIdRef.current }
              : {}),
          },
          {
            signal: controller.signal,
            onOpen: () => {
              opened = true;
              if (!mountedRef.current) return;
              if (retryOf === null) {
                const id = nextId();
                setTurns((previous) => [
                  ...previous,
                  { id, kind: "user", text: question },
                ]);
              } else {
                setTurns((previous) =>
                  previous.filter((turn) => turn.id !== retryOf),
                );
              }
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
          unauthorizedRef.current(question, domain, retryOf !== null);
          return;
        }
        if (opened) {
          // The stream was open: the turn exists, so its wait block becomes a
          // failure turn (no cause line, status line unchanged).
          failTurn(null);
          return;
        }
        if (error instanceof ApiNetworkError) {
          setStatus(CITIZEN_ASK.offline);
        } else if (error instanceof ApiEnvelopeError) {
          if (error.code === "conversation_not_found") {
            adoptConversation(null);
          }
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

  function submit(
    question: string,
    domain: string | null,
    onOpen: () => void,
  ) {
    run(question, domain, onOpen, null);
  }

  function retry(onOpen: () => void) {
    if (busyRef.current) {
      announce(CITIZEN_ASK.busy);
      return;
    }
    const last = turns.at(-1);
    if (!last || last.kind !== "failure") return;
    run(last.question, last.domain, onOpen, last.id);
  }

  function reply(question: string, text: string): boolean {
    if (busyRef.current) {
      announce(CITIZEN_ASK.busy);
      return false;
    }
    const userId = nextId();
    const replyId = nextId();
    setStatus(null);
    setTurns((previous) => [
      ...previous,
      { id: userId, kind: "user", text: question },
      { id: replyId, kind: "text", text },
    ]);
    announce(text);
    return true;
  }

  function hydrate(id: string, drafts: TurnDraft[]) {
    abortRef.current?.abort();
    abortRef.current = null;
    busyRef.current = false;
    setBusy(false);
    setStatus(null);
    adoptConversation(id);
    setTurns(drafts.map((draft) => ({ ...draft, id: nextId() }) as AskTurn));
    announce(CITIZEN_ASK.announceOpened);
  }

  function reset(announceNew = true) {
    abortRef.current?.abort();
    abortRef.current = null;
    busyRef.current = false;
    setBusy(false);
    setStatus(null);
    setRetrieved([]);
    adoptConversation(null);
    setTurns([]);
    if (announceNew) announce(CITIZEN_ASK.announceNew);
  }

  return {
    turns,
    conversationId,
    busy,
    phase,
    retrieved,
    status,
    announcement,
    announceBusy,
    submit,
    retry,
    reply,
    hydrate,
    reset,
  };
}
