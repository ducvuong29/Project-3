"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { PermissionNotice } from "@/components/admin/permission-notice";
import { EmptyState } from "@/components/citizen/empty-state";
import { PageHeader } from "@/components/citizen/page-header";
import { QuestionComposer } from "@/components/citizen/question-composer";
import { useDomains } from "@/lib/citizen/domains";
import { clampQuestion } from "@/lib/citizen/limits";
import { clearDraft, readDraft, writeDraft } from "@/lib/auth/draft";
import { ROUTES } from "@/lib/auth/strings";

type CitizenHomeProps = {
  signedIn: boolean;
  forbidden: boolean;
};

export function CitizenHome({ signedIn, forbidden }: CitizenHomeProps) {
  const router = useRouter();
  const domains = useDomains();
  const [question, setQuestion] = useState("");
  const [domain, setDomain] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Returning from login restores the held question exactly once; nothing is
  // sent automatically (Story 3.10b owns submit).
  useEffect(() => {
    if (!signedIn) return;
    const draft = readDraft();
    if (!draft) return;
    clearDraft();
    setQuestion(clampQuestion(draft.question));
    setDomain(draft.domain);
    // PermissionNotice owns focus (main h1) when the notice is shown.
    if (!forbidden) textareaRef.current?.focus();
  }, [signedIn, forbidden]);

  function startGuestIntent(questionText: string) {
    writeDraft({
      question: clampQuestion(questionText),
      domain,
      returnTo: ROUTES.home,
    });
    router.push(ROUTES.login);
  }

  function handleSample(questionText: string) {
    if (!signedIn) {
      startGuestIntent(questionText);
      return;
    }
    setQuestion(clampQuestion(questionText));
    textareaRef.current?.focus();
  }

  return (
    <div className="flex min-h-svh flex-col">
      <PageHeader
        signedIn={signedIn}
        domains={domains}
        domain={domain}
        onDomainChange={setDomain}
      />
      <main className="mx-auto flex w-full max-w-reading flex-1 flex-col gap-4 px-4 py-6">
        {forbidden ? <PermissionNotice /> : null}
        <EmptyState forbidden={forbidden} onSample={handleSample} />
      </main>
      <QuestionComposer
        signedIn={signedIn}
        value={question}
        onChange={setQuestion}
        onGuestIntent={() => startGuestIntent("")}
        textareaRef={textareaRef}
      />
    </div>
  );
}
