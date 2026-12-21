// The readings API compares local calendar timestamps, without a UTC suffix.
export function rangeStart(days: number, now = new Date()): string {
  if (!days) return "";
  const start = new Date(now);
  start.setDate(now.getDate() - days + 1);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${start.getFullYear()}-${pad(start.getMonth() + 1)}-${pad(start.getDate())}T00:00`;
}

export function numberFilter(value: number | undefined): number | null {
  return value != null && Number.isFinite(value) ? value : null;
}
