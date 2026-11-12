import { CITIZEN_ASK } from "@/lib/strings";

// Surface A user turn: primary-filled, right-aligned, asymmetric tail at the
// bottom-right. The question is rendered exactly as sent and never truncated.
export function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-2xl rounded-br-xs bg-primary px-4 py-2 text-body break-words whitespace-pre-wrap text-primary-foreground md:max-w-[70%]">
        <span className="sr-only">{CITIZEN_ASK.userBubbleLabel}</span>
        <span>{text}</span>
      </p>
    </div>
  );
}
