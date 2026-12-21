import type { Reading } from "./types/api";

type Sample = Pick<Reading, "date" | "litres_remaining" | "refill_detected" | "raw_flags">;

export function trusted(row: Sample) {
  return !row.raw_flags?.includes("noise_suppressed");
}

// Presentation only. Keep the original readings for usage calculations and alerts.
export function displayLitres(row: Sample & Pick<Reading, "stable_litres_remaining">) {
  return trusted(row) ? row.stable_litres_remaining ?? row.litres_remaining : null;
}

// Work on ascending, trusted readings. Net each uninterrupted segment so
// oscillations cancel. A delivery starts a new segment, never a negative use.
export function netUse(rows: Sample[]): number | null {
  let first: number | null = null;
  let last: number | null = null;
  let used = 0;
  let measured = false;
  for (const row of rows) {
    if (row.refill_detected === "y") {
      if (first != null && last != null) used += Math.max(0, first - last);
      first = last = null;
    }
    const level = row.litres_remaining;
    if (level == null || !Number.isFinite(level)) continue;
    if (first == null) first = level;
    else measured = true;
    last = level;
  }
  if (first != null && last != null) used += Math.max(0, first - last);
  return measured ? Number(used.toFixed(2)) : null;
}

export function dailyUse(rows: Sample[]) {
  const buckets = new Map<string, Sample[]>();
  let previous: Sample | undefined;
  for (const row of rows) {
    const date = row.date.slice(0, 10);
    if (!buckets.has(date)) {
      const consecutive = previous && Date.parse(date) - Date.parse(previous.date.slice(0, 10)) === 86400000;
      buckets.set(date, previous && consecutive ? [previous] : []);
    }
    buckets.get(date)!.push(row);
    previous = row;
  }
  return [...buckets].flatMap(([date, bucket]) => {
    const value = netUse(bucket);
    return value == null ? [] : [{ date, value }];
  });
}
