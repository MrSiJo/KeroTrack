import { expect, it } from "vitest";
import { plottedScenarios } from "./forecast";

const line = { run_out: null, order_by: null, next_order_by: null, series: [["2026-01-01", 250] as [string, number]] };

it("plots the selected scenario first and skips unavailable lines", () => {
  const result = plottedScenarios({ normal: line, cold: line, warm: { ...line, series: [] } }, "cold");
  expect(result.map(([key]) => key)).toEqual(["cold", "normal"]);
});
it("prioritises normal when no active scenario exists", () => {
  expect(plottedScenarios({ cold: line, normal: line }, null)[0][0]).toBe("normal");
});
