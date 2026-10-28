// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Dropzone } from "@/components/admin/dropzone";
import { UPLOAD } from "@/lib/strings";

const pdf = (name = "van-ban.pdf") =>
  new File(["%PDF-1.4"], name, { type: "application/pdf" });

function inputOf(container: HTMLElement) {
  return container.querySelector(
    'input[type="file"]',
  ) as HTMLInputElement;
}

describe("Dropzone", () => {
  it("shows the pinned prompt and constraint on a keyboard-operable button", () => {
    render(
      <Dropzone file={null} error={null} onSelect={vi.fn()} onClear={vi.fn()} />,
    );
    const button = screen.getByRole("button", { name: UPLOAD.dropPrompt });
    expect(button).toBeInTheDocument();
    expect(screen.getByText(UPLOAD.dropConstraint)).toBeInTheDocument();
    expect(inputOf(document.body)).toHaveAttribute("accept", "application/pdf");
  });

  it("reports the chosen file", async () => {
    const onSelect = vi.fn();
    const { container } = render(
      <Dropzone file={null} error={null} onSelect={onSelect} onClear={vi.fn()} />,
    );
    const file = pdf();
    fireEvent.change(inputOf(container), { target: { files: [file] } });
    expect(onSelect).toHaveBeenCalledWith(file);
    // The input is reset so choosing the same file again still fires.
    expect(inputOf(container).value).toBe("");
  });

  it("a cancelled picker is a no-op", () => {
    const onSelect = vi.fn();
    const { container } = render(
      <Dropzone file={null} error={null} onSelect={onSelect} onClear={vi.fn()} />,
    );
    fireEvent.change(inputOf(container), { target: { files: [] } });
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("takes the first file when several are dropped", () => {
    const onSelect = vi.fn();
    render(
      <Dropzone file={null} error={null} onSelect={onSelect} onClear={vi.fn()} />,
    );
    const button = screen.getByRole("button", { name: UPLOAD.dropPrompt });
    const zone = button.parentElement as HTMLElement;
    fireEvent.drop(zone, {
      dataTransfer: { files: [pdf("first.pdf"), pdf("second.pdf")] },
    });
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect.mock.calls[0][0].name).toBe("first.pdf");
  });

  it("shows the selected file with its size and clears without a request", async () => {
    const onClear = vi.fn();
    const file = new File(["x".repeat(2048)], "van-ban.pdf", {
      type: "application/pdf",
    });
    render(
      <Dropzone file={file} error={null} onSelect={vi.fn()} onClear={onClear} />,
    );
    expect(screen.getByText("van-ban.pdf")).toBeInTheDocument();
    expect(screen.getByText("2 KB")).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: UPLOAD.clearFile }),
    );
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("renders the pinned error as an alert", () => {
    render(
      <Dropzone
        file={null}
        error="Tệp không dùng được."
        onSelect={vi.fn()}
        onClear={vi.fn()}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Tệp không dùng được.");
  });
});
