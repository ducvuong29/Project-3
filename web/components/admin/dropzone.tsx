"use client";

import { CircleAlert, Upload } from "lucide-react";
import { useRef, useState, type DragEvent, type ChangeEvent } from "react";

import { Button } from "@/components/ui/button";
import { formatFileSize } from "@/lib/admin/upload";
import { UPLOAD } from "@/lib/strings";
import { cn } from "@/lib/utils";

type DropzoneProps = {
  file: File | null;
  error: string | null;
  disabled?: boolean;
  onSelect: (file: File) => void;
  onClear: () => void;
};

export function Dropzone({
  file,
  error,
  disabled = false,
  onSelect,
  onClear,
}: DropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [extraFiles, setExtraFiles] = useState(0);

  function pick(next: File | undefined) {
    if (next) onSelect(next);
  }

  function onChange(event: ChangeEvent<HTMLInputElement>) {
    const next = event.target.files?.[0];
    // Reset so choosing the same file again still fires a change event.
    event.target.value = "";
    if (next) setExtraFiles(0);
    pick(next);
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    setExtraFiles(Math.max(0, event.dataTransfer.files.length - 1));
    pick(event.dataTransfer.files?.[0]);
  }

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div
        data-dragging={dragging && !disabled ? "true" : undefined}
        className={cn(
          "rounded-2xl border-2 border-dashed border-border-strong bg-surface p-2 transition-colors hover:bg-primary-tint",
          dragging && !disabled && "border-primary bg-primary-tint",
        )}
        onDragEnter={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <Button
          id="file-picker"
          type="button"
          variant="ghost"
          disabled={disabled}
          aria-describedby="drop-constraint"
          onClick={() => inputRef.current?.click()}
          className="h-auto min-h-44 w-full flex-col gap-2 rounded-xl px-5 py-5 text-center whitespace-normal hover:bg-transparent hover:text-foreground"
        >
          <Upload aria-hidden="true" className="size-8 text-primary" />
          <span className="text-body font-semibold">{UPLOAD.dropPrompt}</span>
        </Button>
        <p
          id="drop-constraint"
          className="pb-2 text-center text-label font-normal text-muted-foreground"
        >
          {UPLOAD.dropConstraint}
        </p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          className="hidden"
          onChange={onChange}
        />
      </div>

      {file ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface px-4 py-3">
          <div className="min-w-0">
            <p className="truncate text-body-sm font-semibold">{file.name}</p>
            <p className="text-caption text-muted-foreground">
              {formatFileSize(file.size)}
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            className="min-h-touch-target min-w-touch-target"
            onClick={() => {
              setExtraFiles(0);
              onClear();
            }}
            disabled={disabled}
          >
            {UPLOAD.clearFile}
          </Button>
        </div>
      ) : null}

      {extraFiles > 0 && (file || error) ? (
        <p role="status" className="text-body-sm text-muted-foreground">{UPLOAD.extraFiles(extraFiles)}</p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="flex items-start gap-2 rounded-lg bg-destructive-tint p-3 text-body-sm text-destructive"
        >
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      ) : null}
    </div>
  );
}
