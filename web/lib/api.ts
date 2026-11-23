// Browser API client for the FastAPI backend (AD-3). Session JWTs come from the
// Supabase cookie session; every error becomes a typed class so the UI can tell
// an offline request from an envelope the API sent.
import { UPLOAD_ALERTS } from "@/lib/strings";
import { getSupabase } from "@/lib/supabase/client";

const DEFAULT_API_BASE = "http://localhost:8000";

export function apiBase(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL;
  const base = raw && raw.trim() ? raw.trim() : DEFAULT_API_BASE;
  return base.replace(/\/+$/, "");
}

export class ApiNetworkError extends Error {
  constructor() {
    super("network request failed");
    this.name = "ApiNetworkError";
  }
}

export class ApiEnvelopeError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly message_vi: string;
  readonly retryable: boolean;

  constructor(
    status: number,
    code: string | null,
    message_vi: string,
    retryable = false,
  ) {
    super(message_vi);
    this.name = "ApiEnvelopeError";
    this.status = status;
    this.code = code;
    this.message_vi = message_vi;
    this.retryable = retryable;
  }
}

type Envelope = {
  code?: unknown;
  message_vi?: unknown;
  retryable?: unknown;
};

export async function accessToken(): Promise<string | null> {
  try {
    const { data } = await getSupabase().auth.getSession();
    return data.session?.access_token ?? null;
  } catch {
    // Missing env or an unreadable session: let the API answer with its own
    // 401 envelope instead of failing the request locally.
    return null;
  }
}

export async function envelopeError(
  response: Response,
): Promise<ApiEnvelopeError> {
  let body: Envelope | null = null;
  try {
    body = (await response.json()) as Envelope;
  } catch {
    body = null;
  }
  const code = typeof body?.code === "string" ? body.code : null;
  const message =
    typeof body?.message_vi === "string" && body.message_vi.trim()
      ? body.message_vi
      : UPLOAD_ALERTS.generic;
  return new ApiEnvelopeError(
    response.status,
    code,
    message,
    body?.retryable === true,
  );
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (
    init.body !== undefined &&
    !headers.has("Content-Type") &&
    !(init.body instanceof FormData)
  ) {
    headers.set("Content-Type", "application/json");
  }
  const token = await accessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${apiBase()}${path}`, { ...init, headers });
  } catch {
    throw new ApiNetworkError();
  }
  if (!response.ok) throw await envelopeError(response);
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  if (!text) return undefined as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new ApiEnvelopeError(
      response.status,
      null,
      UPLOAD_ALERTS.generic,
      true,
    );
  }
}

// PUT to the signed Storage URL: no Authorization header, and the response is
// not part of the API envelope (Storage answers with XML/empty bodies).
export async function putFile(
  url: string,
  file: Blob,
  onProgress?: (fraction: number) => void,
): Promise<void> {
  // fetch cannot report upload progress; XHR is used only when a listener is
  // given and keeps the same error mapping.
  if (onProgress && typeof XMLHttpRequest !== "undefined") {
    await putFileWithProgress(url, file, onProgress);
    return;
  }
  let response: Response;
  try {
    response = await fetch(url, {
      method: "PUT",
      headers: { "Content-Type": "application/pdf" },
      body: file,
    });
  } catch {
    throw new ApiNetworkError();
  }
  if (!response.ok) throw await envelopeError(response);
}

function putFileWithProgress(
  url: string,
  file: Blob,
  onProgress: (fraction: number) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", "application/pdf");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) {
        onProgress(Math.min(1, event.loaded / event.total));
      }
    };
    xhr.onerror = () => reject(new ApiNetworkError());
    xhr.onabort = () => reject(new ApiNetworkError());
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress(1);
        resolve();
        return;
      }
      envelopeError(new Response(xhr.responseText, { status: xhr.status })).then(
        reject,
        reject,
      );
    };
    xhr.send(file);
  });
}
