"use client";

import { SquarePen } from "lucide-react";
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
import { ReopenNotice } from "@/components/citizen/reopen-notice";
import { QuestionComposer } from "@/components/citizen/question-composer";
import { SourceColumn } from "@/components/citizen/source-column";
import { SourceDialog } from "@/components/citizen/source-dialog";
import { StepProgress } from "@/components/citizen/step-progress";
import { UserBubble } from "@/components/citizen/user-bubble";
import { Button } from "@/components/ui/button";
import type { Citation } from "@/lib/api-types";
import { modeOf, useSourceLayout } from "@/lib/citizen/use-media";
import { useAsk } from "@/lib/citizen/use-ask";
import { useReopen } from "@/lib/citizen/use-reopen";
import { useDomains } from "@/lib/citizen/domains";
import { clampQuestion } from "@/lib/citizen/limits";
import { detectSmallTalk, type SmallTalkIntent } from "@/lib/citizen/small-talk";
import { clearDraft, readDraft, writeDraft } from "@/lib/auth/draft";
import { ROUTES } from "@/lib/auth/strings";
import { CITIZEN_HISTORY, CITIZEN_HOME, SMALL_TALK } from "@/lib/strings";

type CitizenHomeProps = {
  signedIn: boolean;
  forbidden: boolean;
  // `?c=<id>` from the URL: the stored conversation to reopen.
  initialConversationId?: string | null;
};

export function CitizenHome({
  signedIn,
  forbidden,
  initialConversationId = null,
}: CitizenHomeProps) {
  const router = useRouter();
  const domains = useDomains();
  const [question, setQuestion] = useState("");
  const [domain, setDomain] = useState<string | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);
  const [helpTrigger, setHelpTrigger] = useState<HTMLElement | null>(null);
  const [retryOpened, setRetryOpened] = useState(0);
  const layout = useSourceLayout();
  const mode = modeOf(layout);
  const [source, setSource] = useState<{
    citation: Citation;
    key: string;
  } | null>(null);
  const [sourceTrigger, setSourceTrigger] = useState<HTMLElement | null>(null);
  const [selection, setSelection] = useState(0);
  const [dialogOpen, setDialogOpen] = useState(false);
  const restoreSourceFocus = useRef(false);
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

  const reopen = useReopen({
    conversationId: signedIn ? initialConversationId : null,
    onLoaded: ask.hydrate,
    onUnauthorized: () => router.push(`${ROUTES.login}?reason=expired`),
  });
  const reopening = reopen.state.status === "loading";
  const reopenFailed =
    reopen.state.status === "notfound" || reopen.state.status === "error";
  const inThread =
    ask.turns.length > 0 || reopen.state.status !== "idle";

  // The URL follows the active conversation so a reload reopens it. Native
  // replaceState syncs with the Next router and neither scrolls nor re-renders
  // the server page.
  useEffect(() => {
    if (!ask.conversationId) return;
    const target = `${ROUTES.home}?c=${ask.conversationId}`;
    if (window.location.pathname + window.location.search === target) return;
    window.history.replaceState(null, "", target);
  }, [ask.conversationId]);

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

  // A new answer, failure or reply scrolls into view. Focus stays where it is
  // (the composer); smooth scrolling is off under reduced motion.
  const lastTurn = ask.turns.at(-1);
  const lastTurnId = lastTurn?.id ?? null;
  const lastTurnKind = lastTurn?.kind ?? null;
  useEffect(() => {
    if (lastTurnId === null || lastTurnKind === "user") return;
    const node = document.querySelector<HTMLElement>(
      `[data-turn-id="${lastTurnId}"]`,
    );
    if (!node || typeof node.scrollIntoView !== "function") return;
    const reduce =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    node.scrollIntoView({
      block: lastTurnKind === "text" ? "nearest" : "start",
      behavior: reduce ? "auto" : "smooth",
    });
  }, [lastTurnId, lastTurnKind]);

  // Crossing 1024 or 1280 closes an open dialog without moving focus; the
  // selection then shows in the column when it is visible. The first
  // resolution from unknown (null) is not a crossing.
  const previousLayout = useRef(layout);
  useEffect(() => {
    if (previousLayout.current !== null && previousLayout.current !== layout) {
      setDialogOpen(false);
    }
    previousLayout.current = layout;
  }, [layout]);

  const dialogVisible = dialogOpen && mode !== "column";
  useEffect(() => {
    if (dialogVisible || !restoreSourceFocus.current) return;
    restoreSourceFocus.current = false;
    sourceTrigger?.focus();
  }, [dialogVisible, sourceTrigger]);

  function openSource(citation: Citation, key: string, trigger: HTMLElement) {
    setSource({ citation, key });
    setSelection((count) => count + 1);
    setSourceTrigger(trigger);
    if (mode !== "column") setDialogOpen(true);
  }

  function closeSourceDialog() {
    restoreSourceFocus.current = true;
    setDialogOpen(false);
  }

  const sourceBinding = {
    mode,
    selectedKey: source?.key ?? null,
    onOpenSource: openSource,
  };
  // At >= 1280 the source column is reserved from the first paint, so the
  // layout does not jump when the first answer arrives.
  const showColumn = mode === "column";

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

  function handleNewConversation() {
    reopen.dismiss();
    ask.reset();
    window.history.replaceState(null, "", ROUTES.home);
    textareaRef.current?.focus();
  }

  function handleSubmit() {
    if (reopening) return;
    const sent = clampQuestion(question).trim();
    if (!sent) {
      // An empty press never sends, but a busy turn still re-announces.
      if (ask.busy) ask.announceBusy();
      return;
    }
    const intent = detectSmallTalk(sent);
    if (intent) {
      if (ask.reply(sent, smallTalkReply(intent))) setQuestion("");
      return;
    }
    const domainValue = selectedDomain();
    ask.submit(sent, domainValue, () => {
      setQuestion((current) =>
        clampQuestion(current).trim() === sent ? "" : current,
      );
    });
  }

  function smallTalkReply(intent: SmallTalkIntent): string {
    if (intent !== "domains") return SMALL_TALK[intent];
    const labels =
      domains.status === "ready"
        ? domains.domains.map((option) => option.label)
        : [];
    return SMALL_TALK.domains(labels);
  }

  function handleRetry() {
    ask.retry(() => setRetryOpened((count) => count + 1));
  }

  return (
    <div className="flex min-h-svh flex-col">
      <a
        href="#main"
        className="sr-only rounded-md bg-surface text-label text-primary underline focus:not-sr-only focus:fixed focus:px-4 focus:top-2 focus:left-2 focus:z-50 focus:flex focus:min-h-touch-target focus:items-center focus:border focus:border-border-strong"
      >
        {CITIZEN_HOME.skipLink}
      </a>
      <PageHeader
        signedIn={signedIn}
        domains={domains}
        domain={domain}
        onDomainChange={setDomain}
        onHelp={openHelp}
      />
      <div className="flex flex-1 flex-col min-[1280px]:mx-auto min-[1280px]:w-full min-[1280px]:max-w-content min-[1280px]:grid-cols-[minmax(0,720px)_minmax(380px,520px)] min-[1280px]:gap-x-6 min-[1280px]:px-6 min-[1280px]:grid">
        <div className="flex min-w-0 flex-1 flex-col">
          <main
            id="main"
            tabIndex={-1}
            className="mx-auto flex w-full max-w-reading flex-1 flex-col gap-4 px-4 py-6 md:px-6 xl:max-w-none xl:px-0"
          >
            {forbidden ? <PermissionNotice /> : null}
            {!inThread ? (
              <EmptyState forbidden={forbidden} onSample={handleSample} />
            ) : (
              <section className="flex flex-col gap-4">
                <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
                  <h1
                    className="text-display text-foreground"
                    tabIndex={forbidden ? -1 : undefined}
                  >
                    {CITIZEN_HOME.heading}
                  </h1>
                  {signedIn ? (
                    <Button
                      type="button"
                      variant="ghost"
                      className="min-h-touch-target shrink-0"
                      onClick={handleNewConversation}
                    >
                      <SquarePen aria-hidden="true" />
                      {CITIZEN_HISTORY.newConversation}
                    </Button>
                  ) : null}
                </div>
                {reopen.state.status === "ready" && reopen.state.truncated ? (
                  <p className="text-caption text-muted-foreground">
                    {CITIZEN_HISTORY.truncated}
                  </p>
                ) : null}
                {reopening || reopenFailed ? (
                  <ReopenNotice
                    state={reopen.state}
                    onRetry={reopen.retry}
                    onNew={handleNewConversation}
                  />
                ) : null}
                <div className="flex flex-col gap-4">
                  {ask.turns.map((turn, index) => (
                    <div key={turn.id} data-turn-id={turn.id}>
                      {turn.kind === "user" ? (
                        <UserBubble text={turn.text} />
                      ) : turn.kind === "answer" ? (
                        <AnswerCard
                          turnId={turn.id}
                          data={turn}
                          onHelp={openHelp}
                          source={sourceBinding}
                        />
                      ) : turn.kind === "text" ? (
                        <PlainTurn text={turn.text} />
                      ) : (
                        <FailureTurn
                          cause={turn.cause}
                          canRetry={index === ask.turns.length - 1}
                          busy={ask.busy}
                          restored={turn.restored}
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
            busy={ask.busy || reopening}
            error={ask.status}
            textareaRef={textareaRef}
          />
        </div>
        {showColumn ? (
          <SourceColumn
            citation={source?.citation ?? null}
            selection={selection}
          />
        ) : null}
      </div>
      <AskAnnouncer announcement={ask.announcement} />
      <LegendDialog
        open={helpOpen}
        onClose={() => setHelpOpen(false)}
        returnFocusTo={helpTrigger}
      />
      <SourceDialog
        citation={source?.citation ?? null}
        open={dialogVisible}
        onClose={closeSourceDialog}
      />
    </div>
  );
}
