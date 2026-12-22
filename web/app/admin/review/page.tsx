import type { Metadata } from "next";
import { Suspense } from "react";

import { ReviewQueue } from "@/components/admin/review-queue";
import { ADMIN_REVIEW } from "@/lib/strings";

export const metadata: Metadata = { title: ADMIN_REVIEW.title };

// The queue reads its filters from the URL, which needs a Suspense boundary.
export default function AdminReviewPage() {
  return (
    <Suspense fallback={null}>
      <ReviewQueue />
    </Suspense>
  );
}
