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
    const button = screen.getByRole("button", { name: UPLOAD.pickFile });
    expect(button).toBeInTheDocument();
    expect(button).toHaveAccessibleDescription(
      UPLOAD.constraint("PDF", "50 MB"),
    );
    expect(screen.getByText(UPLOAD.constraint("PDF", "50 MB"))).toBeInTheDocument();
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
    const { rerender } = render(
      <Dropzone file={null} error={null} onSelect={onSelect} onClear={vi.fn()} />,
    );
    const zone = screen.getByText(UPLOAD.dropPrompt).parentElement as HTMLElement;
    fireEvent.drop(zone, {
      dataTransfer: { files: [pdf("first.pdf"), pdf("second.pdf")] },
    });
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect.mock.calls[0][0].name).toBe("first.pdf");
    rerender(<Dropzone file={onSelect.mock.calls[0][0]} error={null} onSelect={onSelect} onClear={vi.fn()} />);
    expect(screen.getByRole("status")).toHaveTextContent(UPLOAD.extraFiles(1));
  });

  it("shows a visible drag-active state while a file is over the zone", () => {
    render(
      <Dropzone file={null} error={null} onSelect={vi.fn()} onClear={vi.fn()} />,
    );
    const zone = screen.getByText(UPLOAD.dropPrompt).parentElement as HTMLElement;

    fireEvent.dragEnter(zone);
    expect(zone).toHaveAttribute("data-dragging", "true");
    expect(zone.className).toContain("border-primary");
    expect(zone.className).toContain("bg-primary-tint");
    expect(screen.getByText(UPLOAD.dropOver)).toBeInTheDocument();

    fireEvent.dragLeave(zone);
    expect(zone).not.toHaveAttribute("data-dragging");
    expect(zone.className).not.toContain("border-primary");
  });

  it("shows the selected file with its size and a 44px clear control", async () => {
    const onClear = vi.fn();
    const file = new File(["x".repeat(2048)], "van-ban.pdf", {
      type: "application/pdf",
    });
    render(
      <Dropzone file={file} error={null} onSelect={vi.fn()} onClear={onClear} />,
    );
    expect(screen.getByText("van-ban.pdf")).toBeInTheDocument();
    expect(screen.getByText("2 KB")).toBeInTheDocument();
    const clear = screen.getByRole("button", { name: UPLOAD.clearFile });
    expect(clear).toHaveClass("min-h-touch-target");
    expect(clear).toHaveClass("min-w-touch-target");
    expect(screen.getByText(UPLOAD.fileReady)).toBeInTheDocument();
    await userEvent.click(clear);
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("hides the next-step line once the form says a job exists", () => {
    render(
      <Dropzone
        file={pdf()}
        error={null}
        showNext={false}
        onSelect={vi.fn()}
        onClear={vi.fn()}
      />,
    );
    expect(screen.queryByText(UPLOAD.fileReady)).toBeNull();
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
