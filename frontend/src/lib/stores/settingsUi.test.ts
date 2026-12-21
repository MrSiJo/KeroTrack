import { afterEach, expect, it, vi } from "vitest";
import { get } from "svelte/store";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

it("works when browser storage is unavailable", async () => {
  vi.stubGlobal("localStorage", {
    getItem() { throw new Error("denied"); },
    setItem() { throw new Error("denied"); },
  });
  const { activeGroup } = await import("./settingsUi");
  expect(get(activeGroup)).toBe("tank");
  activeGroup.set("maintenance");
  expect(get(activeGroup)).toBe("maintenance");
});

it("keeps new categories reachable under Advanced", async () => {
  const { categories } = await import("./settingsUi");
  const [everyday, advanced] = categories(["mqtt", "tank", "new_group", "buying"]);
  expect(everyday.groups).toEqual(["tank", "buying", "account"]);
  expect(advanced.groups).toEqual(["mqtt", "new_group", "maintenance"]);
});
