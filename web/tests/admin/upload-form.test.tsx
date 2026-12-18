// @vitest-environment jsdom
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { UploadForm } from "@/app/admin/upload/upload-form";
import { UPLOAD_DRAFT_KEY } from "@/lib/admin/draft";
import { ApiEnvelopeError, ApiNetworkError } from "@/lib/api";
import { FILE_ERRORS, UPLOAD, UPLOAD_ALERTS, UPLOAD_ERRORS } from "@/lib/strings";

const { mockApiFetch, mockPutFile } = vi.hoisted(() => ({
  mockApiFetch: vi.fn(),
  mockPutFile: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: mockApiFetch, putFile: mockPutFile };
});

const DOMAINS = {
  domains: [{ value: "lao_dong", label: "Lao động" }],
};
const ISSUED = {
  doc_id: "doc-1",
  upload_url: "https://storage.test/put",
  expires_at: "2026-10-28T10:00:00Z",
};

type Handler = (path: string, init?: RequestInit) => unknown;

function serve(handler: Handler) {
  mockApiFetch.mockImplementation((path: string, init?: RequestInit) =>
    Promise.resolve().then(() => handler(path, init)),
  );
}

const baseHandler: Handler = (path) => {
  if (path === "/v1/domains") return DOMAINS;
  if (path.startsWith("/v1/documents/check")) return { existing: null };
  if (path === "/v1/documents/upload-url") return ISSUED;
  if (path === "/v1/documents") return { job_id: "job-1" };
  if (path.startsWith("/v1/jobs/")) {
    return {
      job_id: "job-1",
      doc_id: "doc-1",
      state: "running",
      stage: "parse",
      progress: 50,
    };
  }
  if (path === "/v1/documents/doc-1") return { pages_unindexed: 2 };
  throw new Error(`unexpected API call ${path}`);
};

beforeEach(() => {
  mockApiFetch.mockReset();
  mockPutFile.mockReset();
  mockPutFile.mockResolvedValue(undefined);
  serve(baseHandler);
  window.sessionStorage.clear();
  // sha256Hex: 32 zero bytes -> 64 hex zeros.
  vi.stubGlobal("crypto", {
    subtle: {
      digest: vi.fn(async () => new Uint8Array(32).buffer),
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function choosePdf(name = "van-ban.pdf") {
  const file = new File(["%PDF-1.4"], name, { type: "application/pdf" });
  const input = document.querySelector(
    'input[type="file"]',
  ) as HTMLInputElement;
  fireEvent.change(input, { target: { files: [file] } });
  return file;
}

async function setup() {
  const user = userEvent.setup();
  render(<UploadForm resumeJobId={null} />);
  const file = choosePdf();
  return { user, file };
}

const submitButton = () =>
  screen.getByRole("button", { name: UPLOAD.submit });

const paths = () => mockApiFetch.mock.calls.map(([path]) => String(path));

const createBody = () => {
  const call = mockApiFetch.mock.calls.find(
    ([path, init]) =>
      String(path) === "/v1/documents" &&
      (init as RequestInit | undefined)?.method === "POST",
  );
  return JSON.parse((call?.[1] as RequestInit).body as string);
};

async function fillMeta(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByRole("option", { name: "Lao động" });
  await user.type(screen.getByLabelText("Tên văn bản"), "Bộ luật Lao động");
  await user.type(screen.getByLabelText("Số hiệu"), "45/2019/QH14");
  await user.selectOptions(screen.getByLabelText("Loại văn bản"), "luat");
  await user.selectOptions(screen.getByLabelText("Lĩnh vực"), "lao_dong");
  fireEvent.change(screen.getByLabelText("Ngày ban hành"), {
    target: { value: "2019-11-20" },
  });
  fireEvent.change(screen.getByLabelText("Ngày có hiệu lực"), {
    target: { value: "2020-01-01" },
  });
}

describe("UploadForm validation", () => {
  it("sends nothing, renders inline errors and focuses the first invalid field", async () => {
    const { user } = await setup();
    await screen.findByRole("option", { name: "Lao động" });
    await user.click(submitButton());

    expect(
      screen.getByText(UPLOAD_ERRORS.required.title_vi),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Tên văn bản")).toHaveFocus();
    expect(paths()).toEqual(["/v1/domains"]);
    expect(mockPutFile).not.toHaveBeenCalled();
  });

  it("rejects a non-PDF under the dropzone before any request", async () => {
    render(<UploadForm resumeJobId={null} />);
    const bad = new File(["x"], "scan.txt", { type: "text/plain" });
    fireEvent.change(
      document.querySelector('input[type="file"]') as HTMLInputElement,
      { target: { files: [bad] } },
    );
    expect(screen.getByText(FILE_ERRORS.wrongType("scan.txt"))).toBeInTheDocument();
    expect(screen.queryByLabelText("Tên văn bản")).toBeNull();
    expect(paths()).toEqual(["/v1/domains"]);
  });
});

describe("UploadForm submit sequence", () => {
  it("checks, upload-urls, PUTs and creates once, then polls with ?job=", async () => {
    const { user, file } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    await waitFor(() => expect(paths()).toContain("/v1/documents"));

    const all = paths();
    const checkIndex = all.findIndex((path) =>
      path.startsWith("/v1/documents/check"),
    );
    expect(all[checkIndex]).toBe(
      "/v1/documents/check?law_id=45%2F2019%2FQH14",
    );
    expect(all.indexOf("/v1/documents/upload-url")).toBeGreaterThan(checkIndex);
    expect(all.indexOf("/v1/documents")).toBeGreaterThan(
      all.indexOf("/v1/documents/upload-url"),
    );

    expect(mockPutFile).toHaveBeenCalledTimes(1);
    expect(mockPutFile).toHaveBeenCalledWith(
      ISSUED.upload_url,
      file,
      expect.any(Function),
    );

    const urlCall = mockApiFetch.mock.calls.find(
      ([path]) => path === "/v1/documents/upload-url",
    );
    expect(JSON.parse((urlCall?.[1] as RequestInit).body as string)).toEqual({
      file_name: "van-ban.pdf",
      file_size: file.size,
      content_hash: "0".repeat(64),
    });

    const body = createBody();
    expect(body).toMatchObject({
      doc_id: "doc-1",
      title_vi: "Bộ luật Lao động",
      law_id: "45/2019/QH14",
      domain: "lao_dong",
      doc_type: "luat",
      issued_date: "2019-11-20",
      effective_date: "2020-01-01",
    });
    expect(body).not.toHaveProperty("effective_status");
    expect(body).not.toHaveProperty("replaces_doc_id");
    expect(
      mockApiFetch.mock.calls.filter(([path]) => path === "/v1/documents"),
    ).toHaveLength(1);

    await waitFor(() =>
      expect(screen.getByRole("progressbar")).toHaveAttribute(
        "aria-valuenow",
        "50",
      ),
    );
    expect(window.location.search).toBe("?job=job-1");

    const polls = () =>
      paths().filter((path) => path.startsWith("/v1/jobs/")).length;
    expect(polls()).toBe(1);
    // The next poll is scheduled 2 s after the previous response.
    await waitFor(() => expect(polls()).toBeGreaterThanOrEqual(2), {
      timeout: 3500,
    });
  });

  it("asks before replacing a same-number document; cancel sends nothing", async () => {
    serve((path) => {
      if (path === "/v1/domains") return DOMAINS;
      if (path.startsWith("/v1/documents/check")) {
        return {
          existing: {
            doc_id: "old-1",
            title_vi: "Luật cũ",
            status: "ready",
          },
        };
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveAccessibleName(UPLOAD.confirmTitle);
    expect(within(dialog).getByText(/Luật cũ/)).toBeInTheDocument();

    await user.click(
      within(dialog).getByRole("button", { name: UPLOAD.cancel }),
    );
    await waitFor(() =>
      expect(paths()).not.toContain("/v1/documents/upload-url"),
    );
    expect(mockPutFile).not.toHaveBeenCalled();

    await waitFor(() => expect(submitButton()).toBeEnabled());
    await user.click(submitButton());
    const again = await screen.findByRole("alertdialog");
    await user.click(
      within(again).getByRole("button", { name: UPLOAD.confirmReplace }),
    );
    await waitFor(() => expect(paths()).toContain("/v1/documents"));
    expect(createBody().replaces_doc_id).toBe("old-1");
  });

  it("skips the pre-check and sends only the succession pair when declared", async () => {
    const { user } = await setup();
    await fillMeta(user);
    await user.type(
      screen.getByLabelText("Số hiệu văn bản cũ"),
      "10/2012/QH13",
    );
    fireEvent.change(
      screen.getByLabelText("Ngày hết hiệu lực của văn bản cũ"),
      { target: { value: "2021-01-01" } },
    );
    await user.click(submitButton());

    await waitFor(() => expect(paths()).toContain("/v1/documents"));
    expect(
      paths().some((path) => path.startsWith("/v1/documents/check")),
    ).toBe(false);
    const body = createBody();
    expect(body.succeeds_law_id).toBe("10/2012/QH13");
    expect(body.succeeds_expiry_date).toBe("2021-01-01");
    expect(body).not.toHaveProperty("replaces_doc_id");
  });

  it("storage full shows the pinned alert and never renders progress", async () => {
    serve((path) => {
      if (path === "/v1/documents/upload-url") {
        throw new ApiEnvelopeError(507, "storage_full", "Kho lưu trữ đã đầy");
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(
      await screen.findByText(UPLOAD_ALERTS.storageFull),
    ).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(mockPutFile).not.toHaveBeenCalled();
    expect(paths()).not.toContain("/v1/documents");
  });

  it("offline keeps the draft and shows the network alert", async () => {
    serve((path) => {
      if (path.startsWith("/v1/documents/check")) throw new ApiNetworkError();
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(
      await screen.findByText(UPLOAD_ALERTS.uploadNetwork),
    ).toBeInTheDocument();
    expect(
      window.sessionStorage.getItem(UPLOAD_DRAFT_KEY),
    ).toContain("Bộ luật Lao động");
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("a 200 duplicate-bytes response shows the title and the document link", async () => {
    serve((path) => {
      if (path === "/v1/documents") {
        return { doc_id: "doc-9", title_vi: "Bộ luật cũ", status: "ready" };
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(
      await screen.findByText(UPLOAD.duplicateTitle),
    ).toBeInTheDocument();
    expect(screen.getByText("Bộ luật cũ")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: UPLOAD.viewDocument })).toHaveAttribute(
      "href",
      "/admin#doc-doc-9",
    );
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("done shows Sẵn sàng, the unindexed note and clears the draft", async () => {
    serve((path) => {
      if (path.startsWith("/v1/jobs/")) {
        return {
          job_id: "job-1",
          doc_id: "doc-1",
          state: "done",
          stage: "ready",
          progress: 100,
        };
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(await screen.findByText(UPLOAD.ready)).toBeInTheDocument();
    expect(
      await screen.findByText(UPLOAD.unindexed(2)),
    ).toBeInTheDocument();
    await waitFor(() =>
      expect(window.sessionStorage.getItem(UPLOAD_DRAFT_KEY)).toBeNull(),
    );
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "100",
    );
  });

  it("a failed job's Thử lại runs the full submit again", async () => {
    serve((path) => {
      if (path.startsWith("/v1/jobs/")) {
        return {
          job_id: "job-1",
          doc_id: "doc-1",
          state: "failed",
          stage: "gate",
          failure_code: "no_text_layer",
          detail: { pages: 3 },
        };
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    await screen.findByText(UPLOAD.failed);
    await user.click(screen.getByRole("button", { name: UPLOAD.retry }));

    await waitFor(() =>
      expect(
        mockApiFetch.mock.calls.filter(
          ([path, init]) =>
            path === "/v1/documents" &&
            (init as RequestInit | undefined)?.method === "POST",
        ),
      ).toHaveLength(2),
    );
    expect(mockPutFile).toHaveBeenCalledTimes(2);
  });

  it("shows the network alert and keeps the card when a poll fails", async () => {
    let polls = 0;
    serve((path) => {
      if (path.startsWith("/v1/jobs/")) {
        polls += 1;
        if (polls === 1) {
          return {
            job_id: "job-1",
            doc_id: "doc-1",
            state: "running",
            stage: "parse",
          };
        }
        throw new ApiNetworkError();
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(
      await screen.findByText(UPLOAD_ALERTS.pollNetwork, undefined, {
        timeout: 3500,
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toBeInTheDocument();
  });

  it("shows the API message_vi for a non-507 envelope", async () => {
    serve((path) => {
      if (path === "/v1/documents") {
        throw new ApiEnvelopeError(
          400,
          "invalid_metadata",
          "Thông tin văn bản không hợp lệ.",
        );
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(
      await screen.findByText("Thông tin văn bản không hợp lệ."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("ignores a second submit while the first one is in flight", async () => {
    let release: (value: unknown) => void = () => {};
    serve((path) => {
      if (path.startsWith("/v1/documents/check")) {
        return new Promise((resolve) => {
          release = resolve;
        });
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);

    const form = document.querySelector("form") as HTMLFormElement;
    fireEvent.submit(form);
    fireEvent.submit(form);
    await waitFor(() =>
      expect(
        paths().filter((path) => path.startsWith("/v1/documents/check")),
      ).toHaveLength(1),
    );
    release({ existing: null });
    await waitFor(() => expect(paths()).toContain("/v1/documents"));
  });
});

describe("UploadForm feedback and locking", () => {
  it("renders a submit error beside the submit button and moves focus to it", async () => {
    serve((path) => {
      if (path.startsWith("/v1/documents/check")) throw new ApiNetworkError();
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    const message = await screen.findByText(UPLOAD_ALERTS.uploadNetwork);
    const alert = message.closest('[role="alert"]') as HTMLElement;
    expect(alert).toHaveFocus();
    expect(alert.parentElement?.parentElement).toContainElement(submitButton());
    expect(submitButton()).toHaveAttribute("aria-describedby", "submit-error");
    // Admin copy never talks about a citizen question.
    expect(UPLOAD_ALERTS.uploadNetwork).not.toMatch(/câu hỏi|!/i);
  });

  it("shows determinate upload progress while the file is sent", async () => {
    let report: (fraction: number) => void = () => {};
    let finish: () => void = () => {};
    mockPutFile.mockImplementation(
      (_url: string, _file: Blob, onProgress?: (f: number) => void) =>
        new Promise<void>((resolve) => {
          report = onProgress ?? (() => {});
          finish = resolve;
        }),
    );
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    await waitFor(() => expect(mockPutFile).toHaveBeenCalled());
    act(() => report(0.42));
    const bar = screen.getByRole("progressbar", { name: UPLOAD.uploadingLabel });
    expect(bar).toHaveAttribute("aria-valuenow", "42");
    const sending = screen.getByRole("button", { name: UPLOAD.submitting });
    expect(sending).toBeDisabled();
    expect(sending).toHaveAttribute("aria-disabled", "true");

    act(() => finish());
    await waitFor(() =>
      expect(
        screen.queryByRole("progressbar", { name: UPLOAD.uploadingLabel }),
      ).toBeNull(),
    );
  });

  it("locks submit once done and offers the next steps; reset starts a new upload", async () => {
    serve((path) => {
      if (path.startsWith("/v1/jobs/")) {
        return {
          job_id: "job-1",
          doc_id: "doc-1",
          state: "done",
          stage: "ready",
          progress: 100,
        };
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(
      await screen.findByRole("link", { name: UPLOAD.viewInStore }),
    ).toHaveAttribute("href", "/admin#doc-doc-1");
    // The metadata form is gone, so no duplicate submit is reachable.
    expect(screen.queryByRole("button", { name: UPLOAD.submit })).toBeNull();
    const createCalls = () =>
      mockApiFetch.mock.calls.filter(
        ([path, init]) =>
          String(path) === "/v1/documents" &&
          (init as RequestInit | undefined)?.method === "POST",
      ).length;
    expect(createCalls()).toBe(1);

    await user.click(screen.getByRole("button", { name: UPLOAD.uploadAnother }));
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.queryByLabelText("Tên văn bản")).toBeNull();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: UPLOAD.pickFile })).toHaveFocus(),
    );
  });

  it("ignores a submit while the job is running", async () => {
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());
    await screen.findByRole("progressbar");

    expect(submitButton()).toBeDisabled();
    expect(submitButton()).toHaveAttribute("aria-disabled", "true");
    await user.click(submitButton());
    fireEvent.submit(document.querySelector("form") as HTMLFormElement);
    const creates = mockApiFetch.mock.calls.filter(
      ([path, init]) =>
        String(path) === "/v1/documents" &&
        (init as RequestInit | undefined)?.method === "POST",
    );
    expect(creates).toHaveLength(1);
  });
});

describe("UploadForm locking", () => {
  it("disables the whole form after submit until the outcome", async () => {
    let release: (value: unknown) => void = () => {};
    serve((path) => {
      if (path.startsWith("/v1/documents/check")) {
        return new Promise((resolve) => {
          release = resolve;
        });
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    expect(screen.getByLabelText("Tên văn bản")).toBeDisabled();
    expect(screen.getByLabelText("Lĩnh vực")).toBeDisabled();
    expect(screen.getByLabelText("Số hiệu")).toBeDisabled();
    expect(screen.getByRole("button", { name: UPLOAD.pickFile })).toBeDisabled();
    expect(
      screen.getByRole("button", { name: UPLOAD.submitting }),
    ).toBeDisabled();

    await act(async () => {
      release({ existing: null });
    });
    await waitFor(() => expect(paths()).toContain("/v1/documents"));
  });

  it("choosing a new file after a failed job starts a clean job card", async () => {
    serve((path) => {
      if (path.startsWith("/v1/jobs/")) {
        return {
          job_id: "job-1",
          doc_id: "doc-1",
          state: "failed",
          stage: "gate",
          failure_code: "no_text_layer",
        };
      }
      return baseHandler(path);
    });
    const { user } = await setup();
    await fillMeta(user);
    await user.click(submitButton());

    await screen.findByText(UPLOAD.failed);
    choosePdf("van-ban-2.pdf");

    await waitFor(() => expect(screen.queryByText(UPLOAD.failed)).toBeNull());
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.getByText("van-ban-2.pdf")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: UPLOAD.submit }),
    ).toBeEnabled();
  });

  it("shows the expected-article hint and placeholder on both rows", async () => {
    await setup();
    expect(
      screen.getAllByPlaceholderText(UPLOAD.expectedArticlePlaceholder),
    ).toHaveLength(2);
    expect(screen.getAllByText(UPLOAD.expectedArticleHint)).toHaveLength(2);
  });
});

describe("UploadForm resume", () => {
  it("polls an existing ?job= as soon as the form mounts", async () => {
    serve((path) => {
      if (path === "/v1/jobs/job-9") {
        return {
          job_id: "job-9",
          doc_id: "doc-1",
          state: "running",
          stage: "parse",
          progress: 50,
        };
      }
      return baseHandler(path);
    });
    render(<UploadForm resumeJobId="job-9" />);

    await waitFor(() =>
      expect(screen.getByRole("progressbar")).toHaveAttribute(
        "aria-valuenow",
        "50",
      ),
    );
    expect(paths()).toContain("/v1/jobs/job-9");
  });
});

describe("UploadForm draft", () => {
  it("restores a stored draft into the fields on mount", () => {
    window.sessionStorage.setItem(
      UPLOAD_DRAFT_KEY,
      JSON.stringify({
        title_vi: "Bộ luật Lao động (bản lưu)",
        law_id: "45/2019/QH14",
        doc_type: "luat",
        domain: "lao_dong",
        issued_date: "2019-11-20",
        effective_date: "2020-01-01",
        expiry_date: "",
        succeeds_law_id: "",
        succeeds_expiry_date: "",
        test_questions: [
          { question: "", expected_article: "" },
          { question: "", expected_article: "" },
        ],
      }),
    );
    render(<UploadForm resumeJobId={null} />);
    choosePdf();

    expect(screen.getByLabelText("Tên văn bản")).toHaveValue(
      "Bộ luật Lao động (bản lưu)",
    );
    expect(screen.getByLabelText("Số hiệu")).toHaveValue("45/2019/QH14");
  });
});

describe("UploadForm domains", () => {
  it("stays usable when domains fail and loads them on retry", async () => {
    let fail = true;
    serve((path) => {
      if (path === "/v1/domains" && fail) throw new ApiNetworkError();
      return baseHandler(path);
    });
    const user = userEvent.setup();
    render(<UploadForm resumeJobId={null} />);
    choosePdf();

    expect(await screen.findByText(UPLOAD.domainError)).toBeInTheDocument();
    expect(screen.getByLabelText("Lĩnh vực")).toBeDisabled();

    fail = false;
    await user.click(screen.getByRole("button", { name: UPLOAD.retry }));
    expect(
      await screen.findByRole("option", { name: "Lao động" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Lĩnh vực")).toBeEnabled();
  });
});
