import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import type { AskEvent } from "@/lib/api-types";
import { ask, AskContractError, AskUnauthorizedError } from "@/lib/sse";
import { CITIZEN_ASK } from "@/lib/strings";

const { accessToken } = vi.hoisted(() => ({ accessToken: vi.fn() }));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, accessToken, apiBase: () => "http://api.test" };
});

const REQUEST_ID = "11111111-1111-4111-8111-111111111111";

const FINAL = {
  answer_status: "fully",
  trust_summary: {
    emoji: "✅",
    label: "Đủ căn cứ",
    text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
  },
  suggestions: [],
  corpus_as_of: "2026-10-01T00:00:00Z",
  degraded: false,
  usage: { timings_ms: {} },
};

function frame(
  type: string,
  seq: number,
  extra: Record<string, unknown> = {},
): string {
  return `event: ${type}\ndata: ${JSON.stringify({
    type,
    schema_version: 6,
    request_id: REQUEST_ID,
    seq,
    ...extra,
  })}\n\n`;
}

const encoder = new TextEncoder();

function streamResponse(...chunks: string[]): Response {
  return new Response(
    new ReadableStream<Uint8Array>({
      start(controller) {
        for (const chunk of chunks) {
          controller.enqueue(encoder.encode(chunk));
        }
        controller.close();
      },
    }),
    { status: 200, headers: { "Content-Type": "text/event-stream" } },
  );
}

function recording() {
  const events: AskEvent[] = [];
  return {
    events,
    onEvent: (event: AskEvent) => events.push(event),
  };
}

const fetchMock = vi.fn();
const REQUEST = { question: "Hỏi", domain: "lao_dong", history: [] };

beforeEach(() => {
  fetchMock.mockReset();
  accessToken.mockReset();
  accessToken.mockResolvedValue("test-token");
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ask transport", () => {
  it("POSTs only the request with the bearer token and dispatches events", async () => {
    const { events, onEvent } = recording();
    const onOpen = vi.fn();
    fetchMock.mockResolvedValue(
      streamResponse(
        frame("meta", 1, { rung: "prod" }),
        frame("status", 2, { step: "retrieve" }),
        frame("retrieved", 3, { articles: [] }),
        frame("final", 4, FINAL),
      ),
    );

    await ask(REQUEST, { onEvent, onOpen });

    expect(accessToken).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://api.test/v1/ask");
    expect(init.method).toBe("POST");
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer test-token");
    expect(headers.get("Accept")).toBe("text/event-stream");
    expect(JSON.parse(String(init.body))).toEqual(REQUEST);
    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(events.map((event) => event.type)).toEqual([
      "meta",
      "status",
      "retrieved",
      "final",
    ]);
  });

  it("reassembles a CRLF frame split inside its blank line", async () => {
    const final = frame("final", 1, FINAL).replace(/\n/g, "\r\n");
    const separator = final.indexOf("\r\n\r\n");
    const { events, onEvent } = recording();
    fetchMock.mockResolvedValue(
      streamResponse(
        final.slice(0, separator + 1),
        final.slice(separator + 1, separator + 3),
        final.slice(separator + 3),
      ),
    );

    await ask(REQUEST, { onEvent });

    expect(events).toHaveLength(1);
    expect(events[0]?.type).toBe("final");
  });

  it("joins multiple data lines before parsing", async () => {
    const payload = JSON.stringify({
      type: "final",
      schema_version: 6,
      request_id: REQUEST_ID,
      seq: 1,
      ...FINAL,
    });
    const { events, onEvent } = recording();
    fetchMock.mockResolvedValue(
      streamResponse(`event: final\ndata: {\ndata: ${payload.slice(1)}\n\n`),
    );

    await ask(REQUEST, { onEvent });
    expect(events[0]?.type).toBe("final");
  });

  it("maps 401 to AskUnauthorizedError without opening a turn", async () => {
    const onOpen = vi.fn();
    fetchMock.mockResolvedValue(new Response("{}", { status: 401 }));

    await expect(
      ask(REQUEST, { onEvent: vi.fn(), onOpen }),
    ).rejects.toBeInstanceOf(AskUnauthorizedError);
    expect(onOpen).not.toHaveBeenCalled();
  });

  it("keeps the envelope message_vi for a 409", async () => {
    fetchMock.mockResolvedValue(
      new Response(
        JSON.stringify({
          code: "conversation_busy",
          message_vi: CITIZEN_ASK.busy,
          retryable: false,
        }),
        { status: 409 },
      ),
    );

    const error = await ask(REQUEST, { onEvent: vi.fn() }).catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(ApiEnvelopeError);
    const envelope = error as ApiEnvelopeError;
    expect(envelope.status).toBe(409);
    expect(envelope.code).toBe("conversation_busy");
    expect(envelope.message_vi).toBe(CITIZEN_ASK.busy);
  });

  it("uses the citizen fallback for a FastAPI {detail} error", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ detail: [{ msg: "bad" }] }), {
        status: 422,
      }),
    );

    const error = await ask(REQUEST, { onEvent: vi.fn() }).catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(ApiEnvelopeError);
    expect((error as ApiEnvelopeError).code).toBeNull();
    expect((error as ApiEnvelopeError).message_vi).toBe(
      CITIZEN_ASK.sendFailed,
    );
  });

  it("maps a fetch rejection to ApiNetworkError", async () => {
    fetchMock.mockRejectedValue(new TypeError("failed to fetch"));

    await expect(ask(REQUEST, { onEvent: vi.fn() })).rejects.toBeInstanceOf(
      ApiNetworkError,
    );
  });

  it("maps a mid-stream read failure to ApiNetworkError", async () => {
    fetchMock.mockResolvedValue(
      new Response(
        new ReadableStream<Uint8Array>({
          start(controller) {
            controller.enqueue(encoder.encode(frame("meta", 1)));
            controller.error(new Error("connection reset"));
          },
        }),
        { status: 200 },
      ),
    );

    await expect(ask(REQUEST, { onEvent: vi.fn() })).rejects.toBeInstanceOf(
      ApiNetworkError,
    );
  });

  it.each([
    [
      "malformed JSON",
      `event: status\ndata: {oops\n\n`,
      "not JSON",
    ],
    [
      "wrong schema_version",
      `event: status\ndata: {"type":"status","schema_version":3,"request_id":"${REQUEST_ID}","seq":1,"step":"split"}\n\n`,
      "schema_version",
    ],
    [
      "non-increasing seq",
      `${frame("status", 1, { step: "split" })}${frame("status", 1, { step: "check" })}`,
      "seq",
    ],
    [
      "unknown type",
      `event: mystery\ndata: {"type":"mystery","schema_version":6,"request_id":"${REQUEST_ID}","seq":1}\n\n`,
      "unknown event type",
    ],
  ])("logs and throws a contract error for %s", async (_label, body, log) => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    fetchMock.mockResolvedValue(streamResponse(body));

    await expect(ask(REQUEST, { onEvent: vi.fn() })).rejects.toBeInstanceOf(
      AskContractError,
    );
    expect(spy).toHaveBeenCalledWith(expect.stringContaining(log));
  });

  it("throws a contract error when the stream ends without a terminal", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    fetchMock.mockResolvedValue(
      streamResponse(frame("status", 1, { step: "split" })),
    );

    await expect(ask(REQUEST, { onEvent: vi.fn() })).rejects.toBeInstanceOf(
      AskContractError,
    );
  });

  it("stops dispatching frames once a terminal is seen", async () => {
    const { events, onEvent } = recording();
    fetchMock.mockResolvedValue(
      streamResponse(`${frame("final", 1, FINAL)}${frame("final", 2, FINAL)}`),
    );

    await ask(REQUEST, { onEvent });

    expect(events).toHaveLength(1);
  });

  it("does not surface a transport error after a terminal", async () => {
    const { events, onEvent } = recording();
    let sent = false;
    fetchMock.mockResolvedValue(
      new Response(
        new ReadableStream<Uint8Array>({
          pull(controller) {
            if (!sent) {
              sent = true;
              controller.enqueue(encoder.encode(frame("final", 1, FINAL)));
              return;
            }
            controller.error(new Error("connection reset"));
          },
        }),
        { status: 200 },
      ),
    );

    await expect(ask(REQUEST, { onEvent })).resolves.toBeUndefined();
    expect(events).toHaveLength(1);
  });
});
