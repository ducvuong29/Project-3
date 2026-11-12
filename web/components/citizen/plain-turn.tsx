// Plain assistant text turn: a non-Vietnamese final's `message_vi` (and the
// pre-cut clarify text). Backend text renders as a text node only.
export function PlainTurn({ text }: { text: string }) {
  return (
    <p className="text-body break-words whitespace-pre-wrap text-foreground">
      {text}
    </p>
  );
}
