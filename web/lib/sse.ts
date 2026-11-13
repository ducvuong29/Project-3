// POST /v1/ask is a server-sent event stream, and EventSource can neither POST
// nor send an Authorization header. This module owns the fetch, the SSE frame
// parser, the minimal envelope validation and the typed transport errors; the
// shell consumes validated AskEvents and never parses raw stream data.
import type { AskEvent, AskRequest } from "@/lib/api-types";
import {
  accessToken,
  apiBase,
  envelopeError,
  ApiEnvelopeError,
  ApiNetworkError,
} from "@/lib/api";
import { CITIZEN_ASK } from "@/lib/strings";

// Pinned to the generated contract: a schema bump breaks this assignment.
const SCHEMA_VERSION: AskEvent["schema_version"] = 4;

const EVENT_TYPES = new Set<AskEvent["type"]>([
  "meta",
  "status",
  "parts",
  "retrieved",
  "claim",
  "gap",
  "clarify",
  "final",
  "debug",
  "error",
]);

const TERMINALS = new Set<AskEvent["type"]>(["final", "clarify", "error"]);

// The response arrived but the session is gone; the shell saves the draft and
// returns to login instead of showing an ask error.
export class AskUnauthorizedError extends Error {
  constructor() {
    super("ask request is unauthorized");
    this.name = "AskUnauthorizedError";
  }
}

// The stream broke its grammar. Reported as a contract error so the shell logs
// it separately from a transport failure.
export class AskContractError extends Error {
  constructor(reason: string) {
    console.error(`[ask] stream contract error: ${reason}`);
    super(reason);
    this.name = "AskContractError";
  }
}

// The product path sends only these fields. The contract's eval switches
// (rung, eval_mode, question_date, debug, ...) are defaulted server-side and
// are never sent from surface A.
export type AskBody = Pick<
  AskRequest,
  "question" | "domain" | "history" | "conversation_id"
>;

export type AskOptions = {
  signal?: AbortSignal;
  // Called once the 2xx response is open, before the first event is read.
  onOpen?: () => void;
  onEvent: (event: AskEvent) => void;
};

function isAbort(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "name" in error &&
    (error as { name?: unknown }).name === "AbortError"
  );
}

// One SSE frame: data lines are joined with "\n"; other fields are ignored.
function frameData(frame: string): string | null {
  let data: string | null = null;
  for (const line of frame.split(/\r\n|\r|\n/)) {
    if (!line.startsWith("data:")) continue;
    const value = line.slice("data:".length);
    const text = value.startsWith(" ") ? value.slice(1) : value;
    data = data === null ? text : `${data}\n${text}`;
  }
  return data;
}

function validateEvent(value: unknown, lastSeq: number): AskEvent {
  if (typeof value !== "object" || value === null) {
    throw new AskContractError("event data is not a JSON object");
  }
  const record = value as Record<string, unknown>;
  if (
    typeof record.type !== "string" ||
    !EVENT_TYPES.has(record.type as AskEvent["type"])
  ) {
    throw new AskContractError(`unknown event type: ${String(record.type)}`);
  }
  if (record.schema_version !== SCHEMA_VERSION) {
    throw new AskContractError(
      `expected schema_version ${SCHEMA_VERSION}, got ${String(record.schema_version)}`,
    );
  }
  if (typeof record.request_id !== "string") {
    throw new AskContractError("request_id must be a string");
  }
  if (
    typeof record.seq !== "number" ||
    !Number.isInteger(record.seq) ||
    record.seq <= lastSeq
  ) {
    throw new AskContractError(
      `seq must be a strictly increasing integer, got ${String(record.seq)}`,
    );
  }
  return value as AskEvent;
}

export async function ask(
  request: AskBody,
  { signal, onOpen, onEvent }: AskOptions,
): Promise<void> {
  const headers = new Headers({
    Accept: "text/event-stream",
    "Content-Type": "application/json",
  });
  const token = await accessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${apiBase()}/v1/ask`, {
      method: "POST",
      headers,
      body: JSON.stringify(request),
      signal,
    });
  } catch (error) {
    if (isAbort(error) || signal?.aborted) throw error;
    throw new ApiNetworkError();
  }

  if (response.status === 401) throw new AskUnauthorizedError();
  if (!response.ok) {
    const error = await envelopeError(response);
    // envelopeError falls back to the upload copy; replace it with the ask
    // fallback when the API did not send an envelope (for example a FastAPI
    // {detail} 422).
    throw error.code === null
      ? new ApiEnvelopeError(
          error.status,
          null,
          CITIZEN_ASK.sendFailed,
          error.retryable,
        )
      : error;
  }

  const body = response.body;
  if (!body) throw new AskContractError("response has no stream body");
  onOpen?.();

  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let lastSeq = 0;
  let terminal = false;

  function dispatch(frame: string) {
    const data = frameData(frame);
    if (data === null) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(data);
    } catch {
      throw new AskContractError("event data is not JSON");
    }
    const event = validateEvent(parsed, lastSeq);
    lastSeq = event.seq;
    if (TERMINALS.has(event.type)) terminal = true;
    onEvent(event);
  }

  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      // A trailing CR may be the first half of a CRLF split by the chunk
      // boundary; hold it back so it is not read as a line ending too early.
      let pending = "";
      if (buffer.endsWith("\r")) {
        pending = "\r";
        buffer = buffer.slice(0, -1);
      }
      buffer = buffer.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
      buffer += pending;
      let separator = buffer.indexOf("\n\n");
      while (separator !== -1) {
        const frame = buffer.slice(0, separator);
        buffer = buffer.slice(separator + 2);
        dispatch(frame);
        // A terminal ends the turn: drop whatever follows in this chunk and
        // stop reading, so post-terminal frames are never dispatched and a
        // later transport error cannot reach the caller.
        if (terminal) break;
        separator = buffer.indexOf("\n\n");
      }
      if (terminal) break;
    }
  } catch (error) {
    if (isAbort(error) || signal?.aborted) throw error;
    if (error instanceof AskContractError) throw error;
    throw new ApiNetworkError();
  }

  if (!terminal) {
    throw new AskContractError("stream ended without a terminal event");
  }
}
