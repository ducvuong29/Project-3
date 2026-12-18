import { ProgressBar } from "@/components/admin/progress-bar";
import { UPLOAD } from "@/lib/strings";

// Determinate bar for the PUT to the signed upload URL: the XHR upload events
// give real bytes sent, so this is a true percentage.
export function UploadProgress({ percent }: { percent: number }) {
  const value = Math.max(0, Math.min(100, Math.round(percent)));
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2 text-body-sm">
        <span>{UPLOAD.uploading}</span>
        <span className="tabular-nums text-muted-foreground">{value}%</span>
      </div>
      <ProgressBar
        value={value}
        label={UPLOAD.uploadingLabel}
        valueText={`${value}%`}
      />
    </div>
  );
}
