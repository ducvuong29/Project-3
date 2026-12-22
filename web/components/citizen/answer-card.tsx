import {
  AnswerStatusLine,
  type StatusTone,
} from "@/components/citizen/answer-status-line";
import { BlurFade } from "@/components/ui/blur-fade";
import { ClaimText, type SourceBinding } from "@/components/citizen/claim-text";
import { CorpusDisclosure } from "@/components/citizen/corpus-disclosure";
import { ExceptionCallout } from "@/components/citizen/exception-callout";
import { FollowUpQuestions } from "@/components/citizen/follow-up-questions";
import { GapBlock } from "@/components/citizen/gap-block";
import { InterpretationBox } from "@/components/citizen/interpretation-box";
import {
  ReaskButton,
  ReplayDate,
  type ReaskBinding,
} from "@/components/citizen/replay-line";
import { TrustLabel } from "@/components/citizen/trust-label";
import {
  groupRuns,
  isCountingGap,
  isNoteGap,
  statusLine,
  type TrustVariant,
} from "@/lib/citizen/answer";
import type { AnswerData } from "@/lib/citizen/use-ask";
import { ANSWER_CARD, CITIZEN_COMPOSER } from "@/lib/strings";

// The status line's glyph follows the label tone; the text lives in the copy
// registry and the icon is decorative, so the line never encodes meaning by
// color alone.
const STATUS_TONE: Record<TrustVariant, StatusTone> = {
  fully: "ok",
  partial: "warn",
  refused: "refuse",
};

type AnswerCardProps = {
  turnId: number;
  data: AnswerData;
  source: SourceBinding;
  // Only used by answers loaded from history (data.replay).
  reask?: ReaskBinding;
  // Set only on the newest answer while idle: its next-question ideas become chips.
  onFollowUp?: (question: string) => void;
};

// Each claim enters once (motion keeps the settled state across re-renders);
// the stagger is capped so a long answer is never held back.
function Reveal({
  order,
  children,
}: {
  order: number;
  children: React.ReactNode;
}) {
  return (
    <BlurFade direction="up" blur="4px" duration={0.3} delay={Math.min(order, 5) * 0.06}>
      {children}
    </BlurFade>
  );
}

export function AnswerCard({
  turnId,
  data,
  source,
  reask,
  onFollowUp,
}: AnswerCardProps) {
  const { variant, label, text, claims, gaps, parts, final, replay } = data;
  const headingId = `answer-${turnId}-label`;
  const answerClaims = claims.filter((claim) => claim.kind !== "exception");
  const exceptionClaims = claims.filter((claim) => claim.kind === "exception");
  const runs = groupRuns(answerClaims, parts);
  const line = statusLine(final.status_counts, variant, claims);
  const countingGaps = gaps.filter(isCountingGap).map((gap) => gap.text);
  const notes = gaps.filter(isNoteGap);
  const suggestions = variant === "fully" ? [] : final.suggestions;
  const documents = final.documents_searched;

  return (
    <div className="flex flex-col gap-2">
      {line ? (
        <AnswerStatusLine tone={STATUS_TONE[variant]} text={line} />
      ) : null}
      <article
        aria-labelledby={headingId}
        className="overflow-hidden rounded-2xl border border-border bg-surface"
      >
        <TrustLabel
          variant={variant}
          label={label}
          text={text}
          headingId={headingId}
        />
        <div className="flex flex-col gap-5 p-4 sm:p-6">
          {variant === "partial" && final.interpretation ? (
            <InterpretationBox interpretation={final.interpretation} />
          ) : null}
          {runs ? (
            <ol className="flex flex-col gap-4">
              {runs.map((run, index) => (
                <li
                  key={`${run.partId}-${index}`}
                  className="flex flex-col gap-2"
                >
                  {run.title ? (
                    <h3 className="text-body-sm font-semibold break-words text-foreground">
                      {run.title}
                    </h3>
                  ) : null}
                  {run.claims.map((claim) => (
                    <Reveal key={claim.claim_id} order={index}>
                      <ClaimText
                        claim={claim}
                        source={source}
                        turnId={turnId}
                      />
                    </Reveal>
                  ))}
                </li>
              ))}
            </ol>
          ) : (
            answerClaims.map((claim, index) => (
              <Reveal key={claim.claim_id} order={index}>
                <ClaimText claim={claim} source={source} turnId={turnId} />
              </Reveal>
            ))
          )}
          {exceptionClaims.length > 0 ? (
            <ExceptionCallout
              claims={exceptionClaims}
              source={source}
              turnId={turnId}
            />
          ) : null}
          <GapBlock
            showHeading={variant === "partial"}
            gaps={countingGaps}
            suggestions={suggestions}
          />
          {notes.map((note, index) => (
            <p
              key={index}
              className="text-caption break-words whitespace-pre-wrap text-muted-foreground"
            >
              {note.text}
            </p>
          ))}
          {variant === "refused" && documents && documents.length > 0 ? (
            <CorpusDisclosure documents={documents} />
          ) : null}
        </div>
        <footer className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 bg-surface-muted border-t border-border px-4 py-3 text-caption text-muted-foreground">
          <div className="flex min-w-0 flex-col gap-1">
            {replay ? <ReplayDate replay={replay} /> : null}
            <p>
              {exceptionClaims.length > 0 || notes.length > 0
                ? ANSWER_CARD.disclaimerExtended
                : CITIZEN_COMPOSER.disclaimer}
            </p>
          </div>
          {replay && reask ? <ReaskButton replay={replay} reask={reask} /> : null}
        </footer>
      </article>
      {onFollowUp ? (
        <FollowUpQuestions questions={final.follow_ups ?? []} onAsk={onFollowUp} />
      ) : null}
    </div>
  );
}
