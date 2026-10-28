import { redirect } from "next/navigation";

import { ADMIN_ROUTES } from "@/lib/strings";

export default function AdminDocumentsPage() {
  redirect(ADMIN_ROUTES.home);
}
