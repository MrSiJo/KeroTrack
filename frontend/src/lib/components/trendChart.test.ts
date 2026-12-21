import { expect, it } from "vitest";
import { barValue, chartDate, chartStyle } from "./trendChart";

it("uses calendar labels without truncating other categories", () => {
  expect(chartDate("2026-02-18 03:01:02")).toBe("18 Feb");
  expect(chartDate("Refill period 7")).toBe("Refill period 7");
});

it("formats the shared bar tooltip in the unit of the chart", () => {
  expect(barValue(0, "Litres / day")).toBe("0.00 L");
  expect(barValue(35, "Total £")).toBe("£35.00");
  expect(barValue(null, "Total £")).toBe("—");
});

it("confines tooltips and changes scale text with the theme", () => {
  expect(chartStyle("light").tooltip.confine).toBe(true);
  expect(chartStyle("light").text).not.toEqual(chartStyle("dark").text);
});
