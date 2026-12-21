const WINDOW_MIN = 60;

export function bucketMessagesPerMinute(
  timestampsMs: number[],
  nowMs: number,
): number[] {
  const buckets = new Array<number>(WINDOW_MIN).fill(0);
  const start = nowMs - WINDOW_MIN * 60 * 1000;
  for (const t of timestampsMs) {
    if (t < start || t > nowMs) continue;
    const idx = Math.min(
      WINDOW_MIN - 1,
      Math.floor((t - start) / (60 * 1000)),
    );
    buckets[idx] += 1;
  }
  return buckets;
}

export function recentActivity(items: { topic: string; ts: number }[], now: number) {
  const hour = items.filter(item => item.ts * 1000 >= now - WINDOW_MIN * 60000 && item.ts * 1000 <= now);
  return {
    latest: items.length ? Math.max(...items.map(item => item.ts * 1000)) : null,
    topics: new Set(hour.map(item => item.topic)).size,
    times: hour.map(item => item.ts * 1000),
  };
}
