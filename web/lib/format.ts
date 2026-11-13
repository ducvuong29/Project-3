const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;

const ICT_DATE = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Ho_Chi_Minh",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

// dd/mm/yyyy in Asia/Ho_Chi_Minh. A date-only value is already an ICT calendar
// day, so it is formatted from its parts rather than shifted through UTC.
export function formatDateICT(value: string): string {
  const dateOnly = ISO_DATE.exec(value);
  if (dateOnly) return `${dateOnly[3]}/${dateOnly[2]}/${dateOnly[1]}`;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return ICT_DATE.format(date);
}
