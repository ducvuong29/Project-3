import type { Metadata } from "next";

import { DocumentsTable } from "@/components/admin/documents-table";
import { ADMIN_DOCUMENTS } from "@/lib/strings";

export const metadata: Metadata = { title: ADMIN_DOCUMENTS.title };

// The table, its states and the delete flow are client-fetched; this wrapper
// only sets the route metadata.
export default function AdminPage() {
  return <DocumentsTable />;
}
