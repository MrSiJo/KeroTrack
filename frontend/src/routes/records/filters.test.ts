import { expect, it } from "vitest";
import { rangeStart, numberFilter } from "./filters";

it("includes today and uses calendar days over month boundaries", () => {
  const today = new Date(2026, 0, 3, 17, 45);
  expect(rangeStart(7, today)).toBe("2025-12-28T00:00");
  expect(rangeStart(1, today)).toBe("2026-01-03T00:00");
  expect(rangeStart(0, today)).toBe("");
});

it("keeps a zero bound and handles a cleared number field", () => {
  expect(numberFilter(0)).toBe(0);
  expect(numberFilter(-3)).toBe(-3);
  expect(numberFilter(undefined)).toBeNull();
});
