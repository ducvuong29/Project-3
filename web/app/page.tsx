import { PermissionNotice } from "@/components/admin/permission-notice";
import { SessionControls } from "@/components/auth/session-controls";
import { APP_NAME } from "@/lib/app";
import { ADMIN_PAGES } from "@/lib/strings";

type HomePageProps = {
  searchParams: Promise<{ notice?: string | string[] }>;
};

export default async function HomePage({ searchParams }: HomePageProps) {
  const params = await searchParams;
  const notice = Array.isArray(params.notice) ? params.notice[0] : params.notice;
  const forbidden = notice === ADMIN_PAGES.noticeForbidden;

  return (
    <main className="mx-auto flex min-h-screen max-w-reading flex-col items-center justify-center gap-3 p-6 text-center">
      {forbidden ? <PermissionNotice /> : null}
      <h1 className="text-display" tabIndex={forbidden ? -1 : undefined}>
        {APP_NAME}
      </h1>
      <p className="text-body text-muted-foreground">
        Trang chủ đang được xây dựng. Giao diện hỏi đáp sẽ có ở Epic 3.
      </p>
      <SessionControls />
    </main>
  );
}
