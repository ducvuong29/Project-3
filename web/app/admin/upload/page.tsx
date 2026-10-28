import type { Metadata } from "next";

import { UPLOAD } from "@/lib/strings";

import { UploadForm } from "./upload-form";

export const metadata: Metadata = { title: UPLOAD.title };

type UploadPageProps = {
  searchParams: Promise<{ job?: string | string[] }>;
};

// Job ids are opaque tokens; anything else in the URL is ignored.
const JOB_ID = /^[A-Za-z0-9_-]{1,64}$/;

export default async function AdminUploadPage({
  searchParams,
}: UploadPageProps) {
  const params = await searchParams;
  const raw = Array.isArray(params.job) ? params.job[0] : params.job;
  const resumeJobId = raw && JOB_ID.test(raw) ? raw : null;
  return <UploadForm resumeJobId={resumeJobId} />;
}
