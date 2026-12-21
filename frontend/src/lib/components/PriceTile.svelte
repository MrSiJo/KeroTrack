<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "$lib/api";
  import { formatPpl, priceHistory } from "$lib/buying";
  import HeroShell from "./HeroShell.svelte";

  let { target }: { target?: number | null } = $props();
  let prices = $state<[string, number][]>([]);
  let failed = $state(false);
  onMount(async () => {
    try {
      prices = priceHistory((await api.getBuyingQuotes(30)).items).best;
    } catch {
      failed = true;
    }
  });

  let goal = $derived(target != null && target > 0 ? target : null);
  let latest = $derived(prices.at(-1));
  let scale = $derived.by(() => {
    const values = prices.map(([, price]) => price);
    if (goal != null) values.push(goal);
    const low = Math.min(...values);
    const span = Math.max(0.1, Math.max(...values) - low);
    const first = Date.parse(prices[0]?.[0] ?? "");
    const duration = Date.parse(latest?.[0] ?? "") - first;
    return {
      x: (date: string) => 400 * (Date.parse(date) - first) / (duration || 1),
      y: (price: number) => 58 - 52 * (price - low) / span,
    };
  });
</script>

<HeroShell size="tile" accent="blue" label="Oil price" range="30 days" href="/buying"
  headline={latest ? `${formatPpl(latest[1])}/L` : failed ? "Prices unavailable" : "No recent quotes"}
  sub={latest ? `Best standard quote · ${latest[0].slice(0,10)}` : "Open Buying to check supplier prices"}>
  {#if prices.length > 1}
    <svg viewBox="0 0 400 64" class="h-16 w-full" preserveAspectRatio="none" role="img" aria-label="Best daily price including VAT">
      {#if goal != null}
        <path d={`M0 ${scale.y(goal)}h400`} stroke="currentColor" stroke-dasharray="5 4" class="text-text-muted" />
      {/if}
      <polyline points={prices.map(([date, value]) => `${scale.x(date)},${scale.y(value)}`).join(" ")}
        stroke="currentColor" class="text-brand-blue-2" stroke-width="2" vector-effect="non-scaling-stroke" fill="none" />
    </svg>
  {/if}
  {#if goal != null}<p class="text-xs text-text-muted">Target {formatPpl(target)}/L</p>{/if}
</HeroShell>
