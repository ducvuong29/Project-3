// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import {
  IngestProgress,
  progressFor,
  stageIndexFor,
} from "@/components/admin/ingest-progress";
import type { JobStatusResponse } from "@/lib/api-types";
import { FILE_ERRORS, UPLOAD } from "@/lib/strings";

function job(overrides: Partial<JobStatusResponse> = {}): JobStatusResponse {
  return {
    job_id: "job-1",
    doc_id: "doc-1",
    state: "running",
    stage: "parse",
    ...overrides,
  };
}

function renderProgress(
  overrides: Partial<JobStatusResponse> = {},
  options: { fileName?: string; pagesUnindexed?: number | null; onRetry?: () => void } = {},
) {
  return render(
    <IngestProgress
      job={job(overrides)}
      fileName={options.fileName ?? "van-ban.pdf"}
      pagesUnindexed={options.pagesUnindexed ?? null}
      onRetry={options.onRetry ?? vi.fn()}
      retryDisabled={false}
    />,
  );
}

describe("progressFor", () => {
  it.each([
    ["queued", null, 0],
    ["running", "fetch", 25],
    ["running", "gate", 25],
    ["running", "parse", 50],
    ["running", "chunk", 50],
    ["running", "tokenize", 50],
    ["running", "embed", 75],
    ["running", "persist", 75],
    ["running", "index", 75],
    ["running", "verify", 100],
    ["running", "ready", 100],
  ] as const)("%s/%s maps to %i", (state, stage, expected) => {
    expect(progressFor(state, stage)).toBe(expected);
  });

  it("queued is 0 without a stage and done is always 100", () => {
    expect(progressFor("queued", null)).toBe(0);
    expect(progressFor("done", "parse")).toBe(100);
    expect(progressFor("running", "unknown")).toBe(0);
  });
});

describe("stageIndexFor", () => {
  it("maps stage groups and terminal states", () => {
    expect(stageIndexFor("queued", null)).toBe(0);
    expect(stageIndexFor("running", "fetch")).toBe(0);
    expect(stageIndexFor("running", "tokenize")).toBe(1);
    expect(stageIndexFor("running", "persist")).toBe(2);
    expect(stageIndexFor("running", "verify")).toBe(3);
    expect(stageIndexFor("done", null)).toBe(3);
  });
});

describe("IngestProgress", () => {
  it("renders the four pinned stages and the mapped progressbar", () => {
    renderProgress();
    for (const label of UPLOAD.stages) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    const bar = screen.getByRole("progressbar", {
      name: UPLOAD.progressLabel,
    });
    expect(bar).toHaveAttribute("aria-valuenow", "50");
    expect(bar).toHaveAttribute("aria-valuetext", "Phân tích và chia đoạn");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "100");
  });

  it("done shows Sẵn sàng, the completion note and the unindexed pages", () => {
    renderProgress({ state: "done", stage: "ready" }, { pagesUnindexed: 3 });
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "100",
    );
    expect(screen.getByText(UPLOAD.ready)).toBeInTheDocument();
    expect(screen.getByText(UPLOAD.done)).toBeInTheDocument();
    expect(screen.getByText(UPLOAD.unindexed(3))).toBeInTheDocument();
  });

  it("done without unindexed pages omits the note", () => {
    renderProgress({ state: "done", stage: "ready" }, { pagesUnindexed: 0 });
    expect(screen.queryByText(/chưa được lập chỉ mục/)).toBeNull();
  });

  it("failed renders the code, each detail key and a working retry", async () => {
    const onRetry = vi.fn();
    renderProgress(
      {
        state: "failed",
        stage: "gate",
        failure_code: "no_text_layer",
        detail: { pages: 3, source: "scan" },
      },
      { onRetry },
    );
    expect(screen.getByText(UPLOAD.failed)).toBeInTheDocument();
    expect(screen.getByText(FILE_ERRORS.scanned("van-ban.pdf"))).toBeInTheDocument();
    expect(screen.getByText(UPLOAD.failureCode)).toBeInTheDocument();
    expect(screen.getByText("no_text_layer")).toBeInTheDocument();
    expect(screen.getByText("pages")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("source")).toBeInTheDocument();
    expect(screen.getByText("scan")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: UPLOAD.retry }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("failed file_too_large uses the pinned size alert", () => {
    renderProgress({
      state: "failed",
      stage: "gate",
      failure_code: "file_too_large",
    });
    expect(
      screen.getByText(FILE_ERRORS.rejected("van-ban.pdf")),
    ).toBeInTheDocument();
  });

  it("failed without a file name falls back to the pinned generic name", () => {
    renderProgress(
      { state: "failed", stage: "gate", failure_code: "no_text_layer" },
      { fileName: "" },
    );
    expect(
      screen.getByText(FILE_ERRORS.scanned(UPLOAD.fileFallback)),
    ).toBeInTheDocument();
  });
});
