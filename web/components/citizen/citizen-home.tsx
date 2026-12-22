"use client";

import { SquarePen } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Toaster } from "sonner";

import { PermissionNotice } from "@/components/admin/permission-notice";
import { AskAnnouncer } from "@/components/citizen/ask-announcer";
import { AnswerCard } from "@/components/citizen/answer-card";
import { ConversationHeading } from "@/components/citizen/conversation-heading";
import { DomainFilter } from "@/components/citizen/domain-filter";
import { EmptyState, QuestionSuggestions } from "@/components/citizen/empty-state";
import { FailureTurn } from "@/components/citizen/failure-turn";
import { HistoryDrawer } from "@/components/citizen/history-drawer";
import { HistoryNav } from "@/components/citizen/history-nav";
import { LegendDialog } from "@/components/citizen/legend-dialog";
import { Brand, PageHeader } from "@/components/citizen/page-header";
import { PlainTurn } from "@/components/citizen/plain-turn";
import { ReopenNotice } from "@/components/citizen/reopen-notice";
import { QuestionComposer } from "@/components/citizen/question-composer";
import { SourceColumn } from "@/components/citizen/source-column";
import { SourceDialog } from "@/components/citizen/source-dialog";
import { StepProgress } from "@/components/citizen/step-progress";
import { UserBubble } from "@/components/citizen/user-bubble";
import { Button } from "@/components/ui/button";
import { DotPattern } from "@/components/ui/dot-pattern";
import type { Citation } from "@/lib/api-types";
import { modeOf, useSourceLayout } from "@/lib/citizen/use-media";
import { useAsk } from "@/lib/citizen/use-ask";
import { parseConversationId } from "@/lib/citizen/conversation-id";
import { useConversationList } from "@/lib/citizen/use-conversation-list";
import { useReopen } from "@/lib/citizen/use-reopen";
import { useDomains } from "@/lib/citizen/domains";
import { clampQuestion } from "@/lib/citizen/limits";
import { detectSmallTalk, type SmallTalkIntent } from "@/lib/citizen/small-talk";
import { clearDraft, readDraft, writeDraft } from "@/lib/auth/draft";
import { takeLandingFocus } from "@/lib/auth/focus";
import { ROUTES } from "@/lib/auth/strings";
import { CITIZEN_HISTORY, CITIZEN_HOME, SMALL_TALK } from "@/lib/strings";

// How `openConversation` treats the address bar: add a history entry, replace
// the current one, or leave it (back/forward already moved it).
type UrlMode = "push" | "replace" | "none";

type CitizenHomeProps = {
  signedIn: boolean;
  // Avatar initial and staff flag for the account menu; null for guests.
  viewer?: { initial: string; isStaff: boolean } | null;
  forbidden: boolean;
  // `?c=<id>` from the URL: the stored conversation to reopen.
  initialConversationId?: string | null;
};

// Guests and < 1024px: one column, each child caps itself. Signed in at
// >= 1024px the history rail is a full-height column beside this body (see the
// shell in CitizenHome); the body holds the conversation and, from 1280px
// while a citation is open, the source column (conversation >= 512, source
// 380-520, DESIGN.md).
function bodyClass(signedIn: boolean, withSource: boolean): string {
  const base = "flex flex-1 flex-col";
  if (!signedIn) return base;
  const frame =
    "min-[1024px]:mx-auto min-[1024px]:w-full min-[1024px]:max-w-content min-[1024px]:px-6";
  return withSource
    ? `${base} ${frame} min-[1280px]:grid min-[1280px]:grid-cols-[minmax(var(--spacing-qa-min),1fr)_minmax(var(--spacing-source-panel-min),var(--spacing-source-panel-max))] min-[1280px]:gap-x-6`
    : `${base} ${frame}`;
}

export function CitizenHome({
  signedIn,
  viewer = null,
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
  // The source column exists only while a citation is open (>= 1280px); the
  // dialog bands use `dialogOpen`.
  const [sourceOpen, setSourceOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTrigger, setDrawerTrigger] = useState<HTMLElement | null>(null);
  const restoreSourceFocus = useRef(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const emptyHeadingRef = useRef<HTMLHeadingElement>(null);
  // Where focus goes once a rail selection or "new" has taken effect.
  const pendingFocus = useRef<"heading" | "composer" | null>(null);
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

  // The stored conversation on screen (URL, rail); null is an empty home or a
  // thread started here. The rail's active item is ask.conversationId ?? loadId.
  const [loadId, setLoadId] = useState<string | null>(
    signedIn ? initialConversationId : null,
  );
  const reopen = useReopen({
    conversationId: loadId,
    onLoaded: ask.hydrate,
    onUnauthorized: () => router.push(`${ROUTES.login}?reason=expired`),
  });
  const reopening = reopen.state.status === "loading";
  const reopenFailed =
    reopen.state.status === "notfound" || reopen.state.status === "error";
  const inThread =
    ask.turns.length > 0 || reopen.state.status !== "idle";
  const activeId = ask.conversationId ?? loadId;
  const list = useConversationList(signedIn);
  const refreshList = list.refresh;

  // Inside a conversation the h1 and the tab title are its first question.
  const firstQuestion = ask.turns.find((turn) => turn.kind === "user");
  const conversationTitle = firstQuestion
    ? firstQuestion.text.replace(/\s+/g, " ").trim()
    : null;
  useEffect(() => {
    if (!conversationTitle) return;
    const previous = document.title;
    document.title = CITIZEN_HOME.documentTitle(conversationTitle);
    return () => {
      document.title = previous;
    };
  }, [conversationTitle]);

  // The URL follows the active conversation so a reload reopens it. Native
  // replaceState syncs with the Next router and neither scrolls nor re-renders
  // the server page.
  useEffect(() => {
    if (!ask.conversationId) return;
    const target = `${ROUTES.home}?c=${ask.conversationId}`;
    if (window.location.pathname + window.location.search === target) return;
    window.history.replaceState(null, "", target);
  }, [ask.conversationId]);

  // The rail follows the thread: a finished ask moves its conversation to the
  // top (or adds it) without a loading flash.
  const wasBusy = useRef(false);
  useEffect(() => {
    const finished = wasBusy.current && !ask.busy;
    wasBusy.current = ask.busy;
    if (finished && signedIn && ask.conversationId) void refreshList();
  }, [ask.busy, ask.conversationId, signedIn, refreshList]);

  // Back/forward between /?c= entries reopens the conversation they name. A
  // pop that leaves the URL on the open conversation (the source overlay's
  // own history entry) is not a navigation.
  const openRef = useRef<(id: string | null, url: UrlMode) => void>(() => {});
  const activeRef = useRef<string | null>(null);
  activeRef.current = activeId;
  useEffect(() => {
    if (!signedIn) return;
    function onPopState() {
      const requested = new URLSearchParams(window.location.search).get("c");
      const id = parseConversationId(requested);
      if (id !== activeRef.current) openRef.current(id, "none");
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [signedIn]);

  // A rail selection that finished loading moves focus to the conversation
  // heading; hydrate announces the loaded state.
  const reopenStatus = reopen.state.status;
  useEffect(() => {
    if (reopenStatus !== "ready" || pendingFocus.current !== "heading") return;
    pendingFocus.current = null;
    headingRef.current?.focus();
  }, [reopenStatus]);

  // Returning from login restores the held question exactly once; nothing is
  // sent automatically. Without a draft, the one-shot landing flag moves focus
  // to the empty-state heading. PermissionNotice owns focus (main h1) when the
  // notice is shown.
  useEffect(() => {
    if (!signedIn) return;
    const landing = takeLandingFocus();
    const draft = readDraft();
    if (draft) {
      clearDraft();
      setQuestion(clampQuestion(draft.question));
      setDomain(draft.domain);
      if (!forbidden) textareaRef.current?.focus();
      return;
    }
    if (landing && !forbidden) emptyHeadingRef.current?.focus();
  }, [signedIn, forbidden]);

  // The pressed retry button unmounts when the retry opens; if focus was on
  // it, it falls to body and moves to the composer. Terminals never move focus.
  useEffect(() => {
    if (retryOpened === 0) return;
    const active = document.activeElement;
    if (!active || active === document.body) textareaRef.current?.focus();
  }, [retryOpened]);

  // A new user bubble, answer, failure or reply scrolls into view (the wait
  // block follows the bubble). Focus stays where it is (the composer); smooth
  // scrolling is off under reduced motion.
  const lastTurn = ask.turns.at(-1);
  const lastTurnId = lastTurn?.id ?? null;
  const lastTurnKind = lastTurn?.kind ?? null;
  useEffect(() => {
    if (lastTurnId === null) return;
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

  // The drawer only closes when the rail takes over at >= 1024px. A citation
  // stays open across the 1280px breakpoint: it shows in the column or the
  // dialog, whichever the current layout offers.
  useEffect(() => {
    if (layout === null) return;
    if (layout !== "sheet") setDrawerOpen(false);
    if (layout !== "column" && sourceOpen) setDialogOpen(true);
  }, [layout, sourceOpen]);

  const dialogVisible = sourceOpen && dialogOpen && mode !== "column";
  useEffect(() => {
    if (dialogVisible || !restoreSourceFocus.current) return;
    restoreSourceFocus.current = false;
    sourceTrigger?.focus();
  }, [dialogVisible, sourceTrigger]);

  function openSource(citation: Citation, key: string, trigger: HTMLElement) {
    setSource({ citation, key });
    setSelection((count) => count + 1);
    setSourceTrigger(trigger);
    setSourceOpen(true);
    if (mode !== "column") setDialogOpen(true);
  }

  function closeSourceDialog() {
    restoreSourceFocus.current = true;
    setSourceOpen(false);
    setDialogOpen(false);
  }

  function closeSourceColumn() {
    setSourceOpen(false);
    setDialogOpen(false);
    sourceTrigger?.focus();
  }

  const sourceBinding = {
    mode,
    selectedKey: sourceOpen ? (source?.key ?? null) : null,
    onOpenSource: openSource,
  };
  // The column appears on demand (a citation click) and gives its width back
  // when closed; before any answer the conversation has the full width.
  const showColumn = mode === "column" && sourceOpen && source !== null;

  function openHelp(trigger: HTMLElement) {
    setHelpTrigger(trigger);
    setHelpOpen(true);
  }

  // Guest send is deferred auth: hold the question and domain for the login
  // card, then let the auth flow bring the visitor back. No API call here.
  function holdForLogin(questionText: string) {
    writeDraft({
      question: questionText,
      domain: selectedDomain(),
      returnTo: window.location.pathname + window.location.search,
    });
    router.push(ROUTES.login);
  }

  // A sample fills the composer for guests and signed-in users alike; there is
  // no auto-send in either case.
  function handleSample(questionText: string) {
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

  // The one way to change the open conversation: rail, drawer, "new", back/
  // forward and delete all come through here.
  function openConversation(id: string | null, url: UrlMode) {
    if (ask.busy) {
      // A streaming answer is never orphaned by history navigation.
      ask.announceBusy();
      return;
    }
    if (id !== null && id === activeId) {
      // Already open: retry a failed load, otherwise land on its heading.
      if (reopen.state.status === "error") reopen.retry();
      headingRef.current?.focus();
      return;
    }
    // The previous conversation's citation no longer applies.
    setSource(null);
    setSourceOpen(false);
    setDialogOpen(false);
    // "New" announces itself; an opening is announced by hydrate.
    ask.reset(id === null);
    setLoadId(id);
    pendingFocus.current = id === null ? "composer" : "heading";
    if (id === null) textareaRef.current?.focus();
    if (url === "none") return;
    const target = id === null ? ROUTES.home : `${ROUTES.home}?c=${id}`;
    if (window.location.pathname + window.location.search === target) return;
    if (url === "push") window.history.pushState(null, "", target);
    else window.history.replaceState(null, "", target);
  }
  openRef.current = openConversation;

  function handleNewConversation() {
    openConversation(null, "push");
  }

  // A drawer closing after a selection hands focus to the new content instead
  // of the menu button; a plain dismissal keeps Radix's return to the button.
  function drawerCloseFocus(): boolean {
    const target = pendingFocus.current;
    if (target === null) return false;
    if (target === "composer") {
      pendingFocus.current = null;
      textareaRef.current?.focus();
    } else {
      headingRef.current?.focus();
    }
    return true;
  }

  function handleSubmit() {
    if (reopening) return;
    const sent = clampQuestion(question).trim();
    if (!sent) {
      // An empty press never sends, but a busy turn still re-announces.
      if (ask.busy) ask.announceBusy();
      return;
    }
    // Typing into a failed or finished reopen continues from here.
    if (loadId !== null) setLoadId(null);
    const intent = detectSmallTalk(sent);
    if (intent) {
      if (ask.reply(sent, smallTalkReply(intent))) setQuestion("");
      return;
    }
    if (!signedIn) {
      holdForLogin(sent);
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

  // Re-ask on a stale stored answer: the stored question runs again as a new turn of
  // this conversation (the old answer stays). The stored domain is not kept, so
  // it searches all domains.
  function handleReask(questionText: string) {
    if (reopening) return;
    if (ask.busy) {
      ask.announceBusy();
      return;
    }
    if (loadId !== null) setLoadId(null);
    ask.submit(questionText, null, () => {});
  }

  // A next-question chip sends like a typed question: same conversation, the
  // domain currently selected in the composer.
  function handleFollowUp(questionText: string) {
    if (reopening) return;
    if (ask.busy) {
      ask.announceBusy();
      return;
    }
    if (loadId !== null) setLoadId(null);
    ask.submit(clampQuestion(questionText).trim(), selectedDomain(), () => {});
  }

  const navProps = {
    list: list.state,
    activeId,
    onSelect: (id: string) => openConversation(id, "push"),
    onNew: handleNewConversation,
    onRetry: list.retry,
    onDelete: list.remove,
    // The deleted conversation was open: its URL entry points nowhere.
    onDeleted: (id: string) => {
      if (id === activeId) openConversation(null, "replace");
    },
  };

  const composer = (
    <QuestionComposer
      signedIn={signedIn}
      filter={
        <DomainFilter
          domains={domains}
          selected={domain}
          onChange={setDomain}
        />
      }
      showDataNotice={!inThread}
      value={question}
      onChange={setQuestion}
      onSubmit={handleSubmit}
      busy={ask.busy || reopening}
      error={ask.status}
      textareaRef={textareaRef}
    />
  );

  return (
    <div className="flex min-h-svh flex-col bg-surface-muted">
      <a
        href="#main"
        className="sr-only rounded-md bg-surface text-label text-primary underline focus:not-sr-only focus:fixed focus:px-4 focus:top-2 focus:left-2 focus:z-50 focus:flex focus:min-h-touch-target focus:items-center focus:border focus:border-border-strong"
      >
        {CITIZEN_HOME.skipLink}
      </a>
      <div className="flex flex-1 flex-col min-[1024px]:flex-row">
        {signedIn ? (
          <div className="sticky top-0 hidden h-svh w-history-rail shrink-0 flex-col border-r border-border/60 bg-surface-muted min-[1024px]:flex">
            <Brand tagline className="flex flex-col px-4 pt-5 pb-4" />
            <div className="flex min-h-0 flex-1 flex-col px-4 pb-4">
              <HistoryNav {...navProps} />
            </div>
          </div>
        ) : null}
        <div className="relative isolate flex min-w-0 flex-1 flex-col">
          {!inThread ? (
            <DotPattern
              width={20}
              height={20}
              className="-z-10 h-[32rem] mask-[radial-gradient(ellipse_55%_60%_at_50%_35%,black,transparent)]"
            />
          ) : null}
          <PageHeader
            signedIn={signedIn}
            viewer={viewer}
            domains={domains}
            onHelp={openHelp}
            heading={
              inThread ? (
                <ConversationHeading headingRef={headingRef}>
                  {conversationTitle ??
                    (reopening
                      ? CITIZEN_HISTORY.loading
                      : CITIZEN_HOME.heading)}
                </ConversationHeading>
              ) : undefined
            }
            onOpenHistory={(trigger) => {
              setDrawerTrigger(trigger);
              setDrawerOpen(true);
            }}
          />
          <div className={bodyClass(signedIn, showColumn)}>
            <div className="flex min-w-0 flex-1 flex-col">
              <main
                id="main"
                tabIndex={-1}
                className={`mx-auto flex w-full max-w-4xl flex-1 flex-col gap-4 px-4 py-6 md:px-6 ${
                  signedIn ? "min-[1024px]:px-0" : ""
                }`}
              >
                {forbidden ? <PermissionNotice /> : null}
                {!inThread ? (
                  <EmptyState headingRef={emptyHeadingRef} />
                ) : (
                  <section className="flex flex-col gap-4">
                    {signedIn ? (
                      <Button
                        type="button"
                        variant="ghost"
                        // At >= 1024px the rail owns this action.
                        aria-disabled={ask.busy ? "true" : undefined}
                        className="min-h-touch-target self-end min-[1024px]:hidden"
                        onClick={handleNewConversation}
                      >
                        <SquarePen aria-hidden="true" />
                        {CITIZEN_HISTORY.newConversation}
                      </Button>
                    ) : null}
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
                              source={sourceBinding}
                              onFollowUp={
                                index === ask.turns.length - 1 && !ask.busy
                                  ? handleFollowUp
                                  : undefined
                              }
                              reask={{
                                currentCorpusAsOf: domains.corpusAsOf,
                                onReask: handleReask,
                              }}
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
                        <StepProgress
                          phase={ask.phase}
                          retrieved={ask.retrieved}
                        />
                      ) : null}
                    </div>
                  </section>
                )}
                <div className={inThread ? "sticky bottom-0 z-10 mt-auto bg-surface-muted pt-1 pb-[max(0.25rem,env(safe-area-inset-bottom))]" : "sticky"}>
                  {composer}
                </div>
                {!inThread ? <QuestionSuggestions onSample={handleSample} /> : null}
              </main>
            </div>
            <AnimatePresence>
              {showColumn ? (
                <SourceColumn
                  citation={source.citation}
                  selection={selection}
                  onClose={closeSourceColumn}
                />
              ) : null}
            </AnimatePresence>
          </div>
        </div>
      </div>
      {signedIn ? (
        <>
          <HistoryDrawer
            open={drawerOpen}
            onOpenChange={setDrawerOpen}
            onCloseFocus={drawerCloseFocus}
            returnFocusTo={drawerTrigger}
            busy={ask.busy}
            nav={navProps}
          />
          <Toaster />
        </>
      ) : null}
      <AskAnnouncer announcement={ask.announcement} />
      <LegendDialog
        open={helpOpen}
        onClose={() => setHelpOpen(false)}
        returnFocusTo={helpTrigger}
      />
      <SourceDialog
        citation={source?.citation ?? null}
        open={dialogVisible}
        selection={selection}
        layout={layout === "panel" || layout === "sheet" ? layout : null}
        onClose={closeSourceDialog}
      />
    </div>
  );
}
