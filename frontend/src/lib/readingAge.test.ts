import { expect, it } from "vitest";
import { readingAge } from "./readingAge";

it("distinguishes missing, new, and old readings", () => {
  expect(readingAge(null)).toBe("No reading");
  expect(readingAge(0)).toBe("Just now");
  expect(readingAge(125)).toBe("2 min ago");
  expect(readingAge(9600)).toBe("2 h ago");
  expect(readingAge(180000)).toBe("2 days ago");
});
