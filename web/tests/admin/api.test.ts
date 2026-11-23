import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ApiEnvelopeError,
  ApiNetworkError,
  apiBase,
  apiFetch,
  putFile,
} from "@/lib/api";
import { UPLOAD_ALERTS } from "@/lib/strings";

const { getSession } = vi.hoisted(() => ({ getSession: vi.fn() }));

vi.mock("@/lib/supabase/client", () => ({
  getSupabase: () => ({ auth: { getSession } }),
}));

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api.test/");
  getSession.mockResolvedValue({
    data: { session: { access_token: "token-1" } },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

const requestOf = (call: unknown[]) => {
  const [url, init] = call as [string, RequestInit];
  return { url, init, headers: new Headers(init?.headers) };
};

describe("apiBase", () => {
  it("reads NEXT_PUBLIC_API_URL and strips trailing slashes", () => {
    expect(apiBase()).toBe("http://api.test");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "  http://other.test///  ");
    expect(apiBase()).toBe("http://other.test");
  });

  it("falls back to localhost:8000", () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "");
    expect(apiBase()).toBe("http://localhost:8000");
  });
});

describe("apiFetch", () => {
  it("sends the session token, Accept and JSON Content-Type", async () => {
    fetchMock.mockResolvedValue(json({ ok: true }));
    await expect(
      apiFetch("/v1/documents", { method: "POST", body: "{}" }),
    ).resolves.toEqual({ ok: true });
    const { url, init, headers } = requestOf(fetchMock.mock.calls[0]);
    expect(url).toBe("http://api.test/v1/documents");
    expect(init.method).toBe("POST");
    expect(headers.get("authorization")).toBe("Bearer token-1");
    expect(headers.get("accept")).toBe("application/json");
    expect(headers.get("content-type")).toBe("application/json");
  });

  it("omits Authorization without a session and never sets JSON on FormData", async () => {
    getSession.mockResolvedValue({ data: { session: null } });
    fetchMock.mockResolvedValue(json({}));
    const form = new FormData();
    await apiFetch("/v1/x", { method: "POST", body: form });
    const { headers } = requestOf(fetchMock.mock.calls[0]);
    expect(headers.get("authorization")).toBeNull();
    expect(headers.get("content-type")).toBeNull();
  });

  it("turns an envelope into ApiEnvelopeError with its fields", async () => {
    fetchMock.mockResolvedValue(
      json(
        {
          code: "storage_full",
          message_vi: "Kho văn bản đã đầy.",
          retryable: false,
        },
        507,
      ),
    );
    const error = await apiFetch("/v1/x").catch((reason) => reason);
    expect(error).toBeInstanceOf(ApiEnvelopeError);
    expect(error).toMatchObject({
      status: 507,
      code: "storage_full",
      message_vi: "Kho văn bản đã đầy.",
      retryable: false,
    });
  });

  it("falls back to the generic message for a non-JSON error body", async () => {
    fetchMock.mockResolvedValue(
      new Response("<html>bad gateway</html>", { status: 502 }),
    );
    const error = await apiFetch("/v1/x").catch((reason) => reason);
    expect(error).toBeInstanceOf(ApiEnvelopeError);
    expect(error instanceof ApiEnvelopeError && error.message_vi).toBe(
      UPLOAD_ALERTS.generic,
    );
  });

  it("turns a rejected fetch into ApiNetworkError", async () => {
    fetchMock.mockRejectedValue(new TypeError("failed to fetch"));
    await expect(apiFetch("/v1/x")).rejects.toBeInstanceOf(ApiNetworkError);
  });

  it("returns undefined for 204 and an empty body", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(apiFetch("/v1/x")).resolves.toBeUndefined();
    fetchMock.mockResolvedValueOnce(new Response("", { status: 202 }));
    await expect(apiFetch("/v1/x")).resolves.toBeUndefined();
  });
});

describe("putFile", () => {
  it("PUTs the bytes as application/pdf without Authorization", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 200 }));
    const file = new Blob(["%PDF"], { type: "application/pdf" });
    await putFile("https://storage.test/put", file);
    const { url, init, headers } = requestOf(fetchMock.mock.calls[0]);
    expect(url).toBe("https://storage.test/put");
    expect(init.method).toBe("PUT");
    expect(init.body).toBe(file);
    expect(headers.get("content-type")).toBe("application/pdf");
    expect(headers.get("authorization")).toBeNull();
  });

  it("reports upload progress through XHR and maps failures like fetch", async () => {
    type Handler = (() => void) | null;
    class FakeXhr {
      static last: FakeXhr;
      status = 0;
      responseText = "";
      upload: { onprogress: ((e: ProgressEvent) => void) | null } = {
        onprogress: null,
      };
      onload: Handler = null;
      onerror: Handler = null;
      onabort: Handler = null;
      headers: Record<string, string> = {};
      method = "";
      constructor() {
        FakeXhr.last = this;
      }
      open(method: string) {
        this.method = method;
      }
      setRequestHeader(name: string, value: string) {
        this.headers[name] = value;
      }
      send() {}
    }
    vi.stubGlobal("XMLHttpRequest", FakeXhr);
    const seen: number[] = [];
    const ok = putFile("https://storage.test/put", new Blob(["%PDF"]), (f) =>
      seen.push(f),
    );
    FakeXhr.last.upload.onprogress?.({
      lengthComputable: true,
      loaded: 1,
      total: 4,
    } as ProgressEvent);
    FakeXhr.last.status = 200;
    FakeXhr.last.onload?.();
    await ok;
    expect(seen).toEqual([0.25, 1]);
    expect(FakeXhr.last.method).toBe("PUT");
    expect(FakeXhr.last.headers["Content-Type"]).toBe("application/pdf");
    expect(fetchMock).not.toHaveBeenCalled();

    const offline = putFile("https://storage.test/put", new Blob(["x"]), () => {});
    FakeXhr.last.onerror?.();
    await expect(offline).rejects.toBeInstanceOf(ApiNetworkError);

    const rejected = putFile("https://storage.test/put", new Blob(["x"]), () => {});
    FakeXhr.last.status = 507;
    FakeXhr.last.responseText = JSON.stringify({
      code: "storage_full",
      message_vi: "Kho đầy",
    });
    FakeXhr.last.onload?.();
    await expect(rejected).rejects.toBeInstanceOf(ApiEnvelopeError);
  });

  it("maps a failed PUT to the typed error", async () => {
    fetchMock.mockRejectedValue(new TypeError("offline"));
    await expect(
      putFile("https://storage.test/put", new Blob(["x"])),
    ).rejects.toBeInstanceOf(ApiNetworkError);
  });
});
