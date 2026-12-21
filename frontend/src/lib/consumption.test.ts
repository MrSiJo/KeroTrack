import { expect, it } from "vitest";
import { dailyUse, displayLitres, netUse, trusted } from "./consumption";

const row = (hour: number, litres: number, refill = "n") => ({
  date: new Date(Date.UTC(2026, 0, 1, hour)).toISOString(),
  litres_remaining: litres, refill_detected: refill, raw_flags: null,
});

it("shows stable litres without smoothing the inputs to consumption", () => {
  const data = [
    { ...row(0, 120), stable_litres_remaining: 114 },
    { ...row(1, 110), stable_litres_remaining: 113 },
  ];
  expect(data.map(displayLitres)).toEqual([114, 113]);
  expect(netUse(data)).toBe(10);
  expect(displayLitres({ ...row(2, 20), stable_litres_remaining: 0 })).toBe(0);
  expect(displayLitres(row(3, 20))).toBe(20);
  expect(displayLitres({ ...row(4, 0), raw_flags: "noise_suppressed" })).toBeNull();
});

it("splits at deliveries without treating jitter as additional usage", () => {
  const data = [row(0, 120), row(1, 112), row(2, 119), row(3, 115), row(4, 615, "y"), row(5, 611)];
  expect(netUse(data)).toBe(9);
  expect(dailyUse(data)).toEqual([{ date: "2026-01-01", value: 9 }]);
});

it("ignores suppressed readings and distinguishes missing from zero", () => {
  const noise = { ...row(2, 10), raw_flags: "noise_suppressed" };
  expect(trusted(noise)).toBe(false);
  expect(netUse([row(0, 100)])).toBeNull();
  expect(netUse([row(0, 100), row(1, 600, "y")])).toBeNull();
  expect(netUse([row(0, 100), row(1, 100)])).toBe(0);
});

it("counts overnight use once but never assigns a multi-day gap to a day", () => {
  expect(dailyUse([row(0, 100), row(24, 90), row(96, 50)])).toEqual([
    { date: "2026-01-02", value: 10 },
  ]);
});
