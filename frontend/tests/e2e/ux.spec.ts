import { expect, test, type Page } from "@playwright/test";
import type { ViteDevServer } from "vite";

// Run from frontend with npx playwright test ux.spec.ts --workers=1.
// Never use the configured deployment URL, even if PLAYWRIGHT_BASE_URL is set.
test.use({ channel: "chrome", serviceWorkers: "block", reducedMotion: "reduce" });
let server: ViteDevServer;
let origin: string;
test.beforeAll(async () => {
  const { createServer } = await import("vite");
  server = await createServer({ server: { host: "127.0.0.1", port: 5237 } });
  await server.listen();
  origin = new URL(server.resolvedUrls!.local[0]).origin;
});
test.afterAll(async () => { await server?.close(); });

type State = "fresh" | "stale" | "missing";
async function simulate(page: Page, state: State) {
  const age = state === "stale" ? 172800 : 300;
  const now = Date.now();
  const day = (n: number) => new Date(now + n * 86400000).toISOString().slice(0, 10);
  const missing = state === "missing";
  const rows = Array.from({ length: missing ? 0 : 60 }, (_, i) => ({
    id: "demo", date: new Date(now - age * 1000 - i * 86400000).toISOString(),
    litres_remaining: 400 + i * 10, percentage_remaining: 40 + i, bars_remaining: 4,
    temperature: 7, litres_used_since_last: 10, current_ppl: 64, cost_to_fill: "384.00",
    cost_used: "6.40", litres_to_order: 600, heating_degree_days: 8,
    refill_detected: "n", leak_detected: "n",
  }));
  const quotes = Array.from({ length: missing ? 0 : 30 }, (_, i) => ({
    id: i, supplier: "theheatingoilcompany", kind: "quote", ok: 1, urgent: 0,
    litres: 500, fetched_at: new Date(now - i * 86400000).toISOString(),
    delivery_label: "Standard", ppl_effective: (64 + i / 10) / 1.05, total_inc_vat: 320 + i / 2,
  }));
  const scenario = {
    order_by: day(16), run_out: day(30),
    series: Array.from({ length: 6 }, (_, i) => [day(i * 7), 400 - i * 70]),
  };
  const items = [
    { group: "tank", key: "tank.capacity_l", label: "Tank capacity", value_type: "int", value: 1000 },
    { group: "mqtt", key: "mqtt.broker", label: "Broker host", value_type: "string", value: "example.invalid" },
    { group: "mqtt", key: "mqtt.topic_readings", label: "Reading topic", value_type: "string", value: "oil/readings" },
  ];
  const analysis = missing ? null : {
    latest_reading_date: rows[0].date, estimated_days_remaining: 40,
    estimated_empty_date: day(40), avg_daily_consumption_l: 10, days_since_refill: 60,
  };
  const responses: Record<string, unknown> = {
    "setup/status": { needs_setup: false },
    "auth/me": { username: "demo", csrf_token: "demo" },
    health: { status: "ok", db: "ok", mqtt_connected: true, scheduler_running: true,
      last_reading_at: rows[0]?.date ?? null, age_seconds: missing ? null : age },
    status: { reading: rows[0] ?? null, analysis, cost: null },
    "analysis/latest": analysis,
    "mqtt-feed": { items: [{ topic: "sensor/" + "tank".repeat(20), ts: now / 1000 - 60,
      payload: { message: "sample".repeat(30) } }] },
    "buying/summary": {
      state: missing ? "unknown" : "wait", updated_at: new Date(now).toISOString(),
      trigger_ppl: 60, headroom_l: missing ? null : 600,
      best: missing ? null : { ...quotes[0], ppl: 64 }, quotes: quotes.slice(0, 1),
      scenarios: missing ? {} : { normal: scenario }, active_scenario: missing ? null : "normal",
      context: {}, hw_l_per_day: 1, k: 0.5,
    },
    "buying/quotes": { items: quotes },
    settings: { items, groups: { tank: [items[0]], mqtt: items.slice(1) } },
    "settings/schema": { catalogue: items.map(item => ({ ...item, default: item.value })) },
  };
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (!url.pathname.startsWith("/api/")) return route.continue();
    const key = url.pathname.slice(5);
    if (key === "stream") return route.fulfill({ status: 204 });
    if (key === "readings") {
      const q = url.searchParams;
      const filtered = rows.filter(row => row.date >= (q.get("since") ?? "").slice(0, 10));
      if (q.get("order") === "asc") filtered.reverse();
      const offset = Number(q.get("offset"));
      const limit = Number(q.get("limit") ?? 100);
      return route.fulfill({ json: { items: filtered.slice(offset, offset + limit), total: filtered.length, offset, limit } });
    }
    return route.fulfill({ json: key in responses ? responses[key] : { items: [] } });
  });
}

for (const width of [390, 1440]) {
  for (const state of ["fresh", "stale", "missing"] as const) {
    test(`${width}px • ${state} readings`, async ({ page }, info) => {
      test.setTimeout(90000);
      await page.setViewportSize({ width, height: 850 });
      const errors: string[] = [];
      page.on("pageerror", error => errors.push(error.message));
      page.on("console", msg => { if (msg.type() === "error") errors.push(msg.text()); });
      await simulate(page, state);
      const routes = state === "fresh"
        ? ["", "buying", "forecast", "records", "trends", "costs", "mqtt", "settings", "onboarding"]
        : [""];
      for (const route of routes) {
        await page.goto(`${origin}/${route}`, { waitUntil: "networkidle" });
        await expect(page.locator("main")).toBeVisible();
        expect(new URL(page.url()).pathname).toBe("/" + route);
        if (!route && state === "missing") {
          await expect.soft(page.locator("main")).not.toContainText("Phase 6");
          await expect.soft(page.locator("main")).not.toContainText(/\b0%/);
        }
        if (!route && state === "stale") {
          await expect.soft(page.locator("header a[href='/mqtt']")).toContainText(/stale|delayed/i);
        }
        for (const theme of ["dark", "light"]) {
          if (theme === "light") await page.getByLabel("Toggle theme").click();
          await expect(page.locator("html")).toHaveClass(new RegExp(theme));
          const name = `${route || "home"}-${theme}`;
          const path = info.outputPath(`${name}.png`);
          await page.screenshot({ path, animations: "disabled" });
          await info.attach(name, { path, contentType: "image/png" });
          const contentWidth = await page.evaluate(() => document.documentElement.scrollWidth);
          expect.soft(contentWidth, name).toBeLessThanOrEqual(width);
        }
        await page.getByLabel("Toggle theme").click();
      }
      expect([...new Set(errors)]).toEqual([]);
    });
  }
}

for (const width of [390, 1440]) {
  test(`forecast comparison at ${width}px`, async ({ page }, info) => {
    const errors: string[] = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("console", msg => { if (msg.type() === "error") errors.push(msg.text()); });
    await page.setViewportSize({ width, height: 900 });
    await simulate(page, "fresh");
    const comparison = {
      enabled: true,
      latest: { date: "2026-12-21", mode: "weather", reason: "", current_run_out: "2027-02-12", hybrid_run_out: "2027-02-08" },
      horizons: [7, 30, 90].map(days => ({
        days, current_l: days * 3, hybrid_l: days * 3.4, count: days === 7 ? 12 : 0,
        pending: days === 7 ? 7 : 19, excluded: 1,
        current_mae: days === 7 ? 4.3 : null, hybrid_mae: days === 7 ? 3.2 : null,
        current_bias: days === 7 ? -3.1 : null, hybrid_bias: days === 7 ? 0.5 : null,
      })),
      history: [{ date: "2026-12-10", current_l: 21, hybrid_l: 24, actual_l: 23.2, status: "scored" }],
    };
    await page.route("**/api/buying/comparison", route => route.fulfill({ json: comparison }));
    await page.goto(origin + "/forecast");
    const panel = page.getByRole("region", { name: "Forecast comparison" });
    await expect(panel).toContainText("23.8 L");
    await expect(panel).toContainText("+0.5 L");
    await panel.getByText("Recent 7-day forecasts").click();
    await expect(panel).toContainText("23.2 L");
    await panel.screenshot({ path: info.outputPath("comparison.png") });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await panel.getByRole("button", { name: "30 days" }).click();
    await expect(panel).toContainText("102.0 L");
    await expect(panel).toContainText("No scored forecasts yet");
    comparison.latest.mode = "fallback";
    comparison.latest.reason = "Weather unavailable";
    await page.reload();
    await expect(panel).toContainText("Weather unavailable");
    comparison.enabled = false;
    await page.reload({ waitUntil: "networkidle" });
    await expect(panel).toHaveCount(0);
    expect(errors).toEqual([]);
  });
}

test("mobile navigation exposes all routes and logout", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await simulate(page, 'fresh');
  await page.goto(origin + '/records');
  const mobile = page.getByRole("navigation", { name: "Mobile" });
  await expect(mobile).toBeVisible();
  await expect(mobile.getByRole("link")).toHaveText(["Home", "Forecast", "Buying", "History"]);
  await expect(mobile.locator('[aria-current="page"]')).toHaveText("History");
  const more = mobile.getByRole("button", { name: "More" });
  await more.click();
  const menu = page.getByRole("dialog");
  await expect(menu.getByRole("link", { name: "System health" })).toHaveAttribute("href", "/mqtt");
  await expect(menu.getByRole("button", { name: "Log out" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await expect(more).toBeFocused();
});

test("dashboard offers decision shortcuts", async ({ page }) => {
  await simulate(page, "fresh");
  await page.goto(origin);
  const main = page.locator("main");
  await expect(main.getByRole("link", { name: "Oil price" })).toBeVisible();
  for (const path of ["trends", "forecast", "costs", "buying"]) {
    const link = main.locator(`a[href="/${path}"]`).first();
    await link.click();
    await expect(page).toHaveURL(origin + "/" + path);
    await page.goto(origin);
  }
});

test("quoted volume and savings match across Home and Buying", async ({ page }, info) => {
  await simulate(page, "fresh");
  await page.setViewportSize({ width: 390, height: 850 });
  for (const route of ["", "buying", "forecast"]) {
    await page.goto(origin + "/" + route, { waitUntil: "networkidle" });
    if (route !== "forecast") {
      await expect(page.getByText("Wait to buy")).toBeVisible();
      await expect(page.getByText(/500 L would cost £20.00 less/)).toBeVisible();
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
    await page.screenshot({ path: info.outputPath((route || "home") + ".png") });
  }
});

test("history filters, chart ranges and cost guidance fit on mobile", async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await simulate(page, "fresh");
  for (const route of ["records", "trends", "costs"]) {
    await page.goto(origin + "/" + route, { waitUntil: "networkidle" });
    if (route === "records") {
      await page.getByRole("button", { name: "7 days" }).click();
      await page.locator("summary").filter({ hasText: "Filters" }).click();
      await expect(page.getByText("From", {exact: true})).toBeVisible();
    } else if (route === "trends") {
      await page.getByRole("radio", { name: "7d" }).click();
      await expect(page.getByText("7 days", {exact: true})).toBeVisible();
    } else {
      await expect(page.getByText("Check your refill history")).toBeVisible();
    }
    await page.screenshot({ path: info.outputPath(route + ".png") });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  }
});

test("mobile settings search and onboarding steps", async ({page}, info) => {
  await simulate(page, "fresh");
  await page.setViewportSize({ width: 390, height: 850 });
  await page.goto(origin + "/settings");
  await page.getByLabel("Settings category").selectOption("mqtt");
  await expect(page.getByLabel("Broker host")).toBeVisible();
  await page.getByLabel("Search all settings").fill("capacity");
  await expect(page.getByLabel("Tank capacity")).toBeVisible();
  await page.goto(origin + "/onboarding");
  for (const step of ["Tank", "Boiler"]) {
    await page.getByRole("button", { name: /Next/ }).click();
    await expect(page.getByRole("button", { name: step === "Tank" ? /Next.*Boiler/ : /Save and finish/ })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
    await page.screenshot({ path: info.outputPath(step + ".png") });
  }
});
