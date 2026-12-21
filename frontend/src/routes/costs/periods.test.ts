import { expect, test } from "vitest";
import { pounds, efficiencyRows } from "./periods";

test("missing costs aren't zero and currency precedes the amount", () => {
  expect(pounds(null)).toBe("—");
  expect(pounds(0)).toBe("£0.00");
  expect(pounds(123.4)).toBe("£123.40");
});

test("compare only measured values per degree day, retaining actual zeros", () => {
  expect(efficiencyRows([
    { end_date: "2026-02-10", cost_per_hdd: null },
    { end_date: "2026-01-01", consumption_per_hdd: 0, cost_per_hdd: 1 },
    { end_date: "2025-10-01", consumption_per_hdd: 2 },
  ])).toEqual([
    { date: "2026-01-01", cost: 1, litres: 0 },
    { date: "2025-10-01", cost: null, litres: 2 },
  ]);
});
