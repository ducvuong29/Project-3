import { UPLOAD } from "@/lib/strings";

// Determinate bar for the PUT to the signed upload URL. The fill width follows
// the bytes sent and is never animated, so reduced motion needs no override.
export function UploadProgress({ percent }: { percent: number }) {
  const value = Math.max(0, Math.min(100, Math.round(percent)));
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2 text-body-sm">
        <span>{UPLOAD.uploading}</span>
        <span className="tabular-nums text-muted-foreground">{value}%</span>
      </div>
      <div
        role="progressbar"
        aria-label={UPLOAD.uploadingLabel}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value}
        aria-valuetext={`${value}%`}
        className="h-2 w-full overflow-hidden rounded-full bg-surface-muted"
      >
        <div className="h-full bg-primary" style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}
