import { SessionControls } from "@/components/auth/session-controls";
import { APP_NAME } from "@/lib/app";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-reading flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-display">{APP_NAME}</h1>
      <p className="text-body text-muted-foreground">
        Trang chủ đang được xây dựng. Giao diện hỏi đáp sẽ có ở Epic 3.
      </p>
      <SessionControls />
    </main>
  );
}
