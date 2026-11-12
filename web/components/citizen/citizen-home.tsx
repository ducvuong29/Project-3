"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { PermissionNotice } from "@/components/admin/permission-notice";
import { AskAnnouncer } from "@/components/citizen/ask-announcer";
import { AnswerCard } from "@/components/citizen/answer-card";
import { EmptyState } from "@/components/citizen/empty-state";
import { FailureTurn } from "@/components/citizen/failure-turn";
import { LegendDialog } from "@/components/citizen/legend-dialog";
import { PageHeader } from "@/components/citizen/page-header";
import { PlainTurn } from "@/components/citizen/plain-turn";
import { QuestionComposer } from "@/components/citizen/question-composer";
import { StepProgress } from "@/components/citizen/step-progress";
import { UserBubble } from "@/components/citizen/user-bubble";
import { useAsk } from "@/lib/citizen/use-ask";
import { useDomains } from "@/lib/citizen/domains";
import { clampQuestion } from "@/lib/citizen/limits";
import { clearDraft, readDraft, writeDraft } from "@/lib/auth/draft";
import { ROUTES } from "@/lib/auth/strings";
import { CITIZEN_HOME } from "@/lib/strings";

type CitizenHomeProps = {
  signedIn: boolean;
  forbidden: boolean;
};

export function CitizenHome({ signedIn, forbidden }: CitizenHomeProps) {
  const router = useRouter();
  const domains = useDomains();
  const [question, setQuestion] = useState("");
  const [domain, setDomain] = useState<string | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);
  const [helpTrigger, setHelpTrigger] = useState<HTMLElement | null>(null);
  const [retryOpened, setRetryOpened] = useState(0);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const ask = useAsk({
    onUnauthorized: (sentQuestion, sentDomain, isRetry) => {
      // A retry keeps the composer draft; if it is empty the retried question
      // is what the citizen would otherwise lose.
      const useDraft = isRetry && question.trim() !== "";
      writeDraft({
        question: useDraft ? clampQuestion(question) : sentQuestion,
        domain: useDraft ? domain : sentDomain,
        returnTo: ROUTES.home,
      });
      router.push(`${ROUTES.login}?reason=expired`);
    },
  });

  // Returning from login restores the held question exactly once; nothing is
  // sent automatically.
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

  // The pressed retry button unmounts when the retry opens; if focus was on
  // it, it falls to body and moves to the composer. Terminals never move focus.
  useEffect(() => {
    if (retryOpened === 0) return;
    const active = document.activeElement;
    if (!active || active === document.body) textareaRef.current?.focus();
  }, [retryOpened]);

  function openHelp(trigger: HTMLElement) {
    setHelpTrigger(trigger);
    setHelpOpen(true);
  }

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

  // Read the domain at submit time and validate it against the loaded options;
  // an unknown value sends null and re-selects the all-options chip.
  function selectedDomain(): string | null {
    if (domain === null) return null;
    const known =
      domains.status === "ready" &&
      domains.domains.some((option) => option.value === domain);
    if (known) return domain;
    setDomain(null);
    return null;
  }

  function handleSubmit() {
    const sent = clampQuestion(question).trim();
    if (!sent) {
      // An empty press never sends, but a busy turn still re-announces.
      if (ask.busy) ask.announceBusy();
      return;
    }
    const domainValue = selectedDomain();
    ask.submit(sent, domainValue, () => {
      setQuestion((current) =>
        clampQuestion(current).trim() === sent ? "" : current,
      );
    });
  }

  function handleRetry() {
    ask.retry(() => setRetryOpened((count) => count + 1));
  }

  return (
    <div className="flex min-h-svh flex-col">
      <PageHeader
        signedIn={signedIn}
        domains={domains}
        domain={domain}
        onDomainChange={setDomain}
        onHelp={openHelp}
      />
      <main className="mx-auto flex w-full max-w-reading flex-1 flex-col gap-4 px-4 py-6">
        {forbidden ? <PermissionNotice /> : null}
        {ask.status ? (
          <p role="status" className="text-body-sm text-muted-foreground">
            {ask.status}
          </p>
        ) : null}
        {ask.turns.length === 0 ? (
          <EmptyState forbidden={forbidden} onSample={handleSample} />
        ) : (
          <section className="flex flex-col gap-4">
            <h1
              className="text-display text-foreground"
              tabIndex={forbidden ? -1 : undefined}
            >
              {CITIZEN_HOME.heading}
            </h1>
            <div className="flex flex-col gap-4">
              {ask.turns.map((turn, index) => (
                <div key={turn.id}>
                  {turn.kind === "user" ? (
                    <UserBubble text={turn.text} />
                  ) : turn.kind === "answer" ? (
                    <AnswerCard turnId={turn.id} data={turn} onHelp={openHelp} />
                  ) : turn.kind === "text" ? (
                    <PlainTurn text={turn.text} />
                  ) : (
                    <FailureTurn
                      cause={turn.cause}
                      canRetry={index === ask.turns.length - 1}
                      busy={ask.busy}
                      onRetry={handleRetry}
                    />
                  )}
                </div>
              ))}
              {ask.busy ? (
                <StepProgress phase={ask.phase} retrieved={ask.retrieved} />
              ) : null}
            </div>
          </section>
        )}
      </main>
      <QuestionComposer
        signedIn={signedIn}
        value={question}
        onChange={setQuestion}
        onGuestIntent={() => startGuestIntent("")}
        onSubmit={handleSubmit}
        busy={ask.busy}
        textareaRef={textareaRef}
      />
      <AskAnnouncer announcement={ask.announcement} />
      <LegendDialog
        open={helpOpen}
        onClose={() => setHelpOpen(false)}
        returnFocusTo={helpTrigger}
      />
    </div>
  );
}
