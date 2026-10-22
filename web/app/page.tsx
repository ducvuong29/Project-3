import { APP_NAME } from "@/lib/app";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-3xl font-semibold">{APP_NAME}</h1>
      <p className="text-base text-gray-600">
        Trang chủ đang được xây dựng. Giao diện hỏi đáp sẽ có ở Epic 3.
      </p>
    </main>
  );
}
