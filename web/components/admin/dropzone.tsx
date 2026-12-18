"use client";

import { Check, CircleAlert, FileText, Upload } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useRef, useState, type ChangeEvent, type DragEvent } from "react";

import { Button } from "@/components/ui/button";
import { BorderBeam } from "@/components/ui/border-beam";
import {
  ACCEPTED_LABEL,
  ACCEPTED_MIME,
  MAX_FILE_BYTES,
  formatFileSize,
} from "@/lib/admin/upload";
import { transition } from "@/lib/motion";
import { UPLOAD } from "@/lib/strings";
import { cn } from "@/lib/utils";

type DropzoneProps = {
  file: File | null;
  error: string | null;
  disabled?: boolean;
  // Next-step line under the file; the form hides it once a job exists.
  showNext?: boolean;
  onSelect: (file: File) => void;
  onClear: () => void;
};

export function Dropzone({
  file,
  error,
  disabled = false,
  showNext = true,
  onSelect,
  onClear,
}: DropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [extraFiles, setExtraFiles] = useState(0);
  const reduced = useReducedMotion() === true;
  const over = dragging && !disabled;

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
      <motion.div
        data-dragging={over ? "true" : undefined}
        animate={{ scale: over && !reduced ? 1.01 : 1 }}
        transition={transition.base}
        className={cn(
          "relative flex flex-col items-center gap-3 rounded-2xl border-2 border-dashed border-border-strong bg-surface px-4 py-8 text-center transition-colors",
          over && "border-primary bg-primary-tint",
        )}
        onDragEnter={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={(event) => {
          // Moving across children also fires dragleave; only clear on exit.
          if (!event.currentTarget.contains(event.relatedTarget as Node | null))
            setDragging(false);
        }}
        onDrop={onDrop}
      >
        <Upload
          aria-hidden="true"
          className={cn("size-8 text-muted-foreground", over && "text-primary")}
        />
        <p className="text-body font-semibold">
          {over ? UPLOAD.dropOver : UPLOAD.dropPrompt}
        </p>
        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
          <span className="text-body-sm text-muted-foreground">
            {UPLOAD.dropOr}
          </span>
          <Button
            id="file-picker"
            type="button"
            variant="outline"
            disabled={disabled}
            aria-describedby="drop-constraint"
            onClick={() => inputRef.current?.click()}
          >
            {UPLOAD.pickFile}
          </Button>
        </div>
        <p
          id="drop-constraint"
          className="text-label font-normal text-muted-foreground"
        >
          {UPLOAD.constraint(ACCEPTED_LABEL, formatFileSize(MAX_FILE_BYTES))}
        </p>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED_MIME}
          tabIndex={-1}
          aria-hidden="true"
          className="hidden"
          onChange={onChange}
        />
        {over ? <BorderBeam size={120} duration={3} borderWidth={2} /> : null}
      </motion.div>

      {file ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface px-4 py-3">
          <div className="flex min-w-0 items-center gap-3">
            <FileText
              aria-hidden="true"
              className="size-5 shrink-0 text-muted-foreground"
            />
            <div className="min-w-0">
              <p className="truncate text-body-sm font-semibold">{file.name}</p>
              <p className="text-caption text-muted-foreground">
                {formatFileSize(file.size)}
              </p>
            </div>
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
          {showNext ? (
            <p className="flex basis-full items-start gap-2 text-body-sm text-ok">
              <Check aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
              {UPLOAD.fileReady}
            </p>
          ) : null}
        </div>
      ) : null}

      {extraFiles > 0 && (file || error) ? (
        <p role="status" className="text-body-sm text-muted-foreground">
          {UPLOAD.extraFiles(extraFiles)}
        </p>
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
