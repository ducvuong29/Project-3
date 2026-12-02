const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// A `?c=` value that can name a conversation; anything else is ignored (plain
// home) rather than sent to the API.
export function parseConversationId(
  value: string | null | undefined,
): string | null {
  return value && UUID.test(value) ? value : null;
}
