import type { BuyingScenario } from "$lib/types/api";

export function plottedScenarios(scenarios: Record<string, BuyingScenario>, active: string | null) {
  const primary = active ?? "normal";
  return Object.entries(scenarios)
    .filter(([, scenario]) => scenario.series?.length)
    .sort(([a], [b]) => Number(b === primary) - Number(a === primary));
}
