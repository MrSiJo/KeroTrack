import { formatShortDate } from "$lib/countdown";

export function chartDate(value: string | number) {
  const s = String(value);
  return /^\d{4}-\d{2}-\d{2}(?:$|[T ])/.test(s) ? formatShortDate(s) : s;
}

export function barValue(value: unknown, label: string) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return label.includes("£") ? `£${value.toFixed(2)}` : `${value.toFixed(2)} L`;
}

export function chartStyle(theme: "light" | "dark") {
  const light = theme === "light";
  const text = light ? "#475569" : "#cbd5e1";
  const grid = light ? "#e2e8f0" : "#334155";
  return {
    text, grid,
    blue: light ? "#1d4ed8" : "#60a5fa",
    teal: light ? "#0f766e" : "#2dd4bf",
    amber: light ? "#b45309" : "#fbbf24",
    tooltip: { confine: true, renderMode: "richText" as const },
    axis: {
      nameTextStyle: { color: text },
      axisLabel: { color: text, hideOverlap: true },
      splitLine: { lineStyle: { color: grid } },
    },
  };
}
