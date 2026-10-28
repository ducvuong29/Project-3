import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ADMIN_PAGES, ADMIN_ROUTES } from "@/lib/strings";

// Story 2.8 owns the document table; this screen is only the empty state.
export default function AdminPage() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-display">{ADMIN_PAGES.documentsTitle}</h1>
      <Card className="p-6">
        <p className="text-body text-muted-foreground">{ADMIN_PAGES.empty}</p>
        <Button asChild className="min-h-touch-target self-start">
          <Link href={ADMIN_ROUTES.upload}>{ADMIN_PAGES.emptyAction}</Link>
        </Button>
      </Card>
    </div>
  );
}
