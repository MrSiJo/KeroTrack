<script lang="ts">
  import { onMount } from "svelte";

  import { api } from "$lib/api";
  import PriceTile from "$lib/components/PriceTile.svelte";
  import HeroTrends from "$lib/components/HeroTrends.svelte";
  import OrderCountdown from "$lib/components/OrderCountdown.svelte";
  import TankHeroPanel from "$lib/components/TankHeroPanel.svelte";
  import { liveStatus } from "$lib/stores/liveStatus";
  import { settings } from "$lib/stores/settings";
  import type { BuyingSummary } from "$lib/types/api";

  // One runway fetch for the whole dashboard, shared by the cards below.
  let summary = $state<BuyingSummary | null>(null);
  let summaryFailed = $state(false);

  onMount(() => {
    void liveStatus.refresh();
    void settings.refresh();
    api
      .getBuyingSummary()
      .then((s) => (summary = s))
      .catch(() => (summaryFailed = true));
  });

  let reading = $derived($liveStatus.status?.reading);
</script>

<div class="grid min-w-0 grid-cols-1 gap-4">
  <OrderCountdown {summary} failed={summaryFailed} linkToBuying />
  {#if reading}
    <TankHeroPanel {summary} {summaryFailed} />
  {:else if $liveStatus.loading}
    <p role="status">Checking tank level…</p>
  {:else}
    <section class="space-y-2 rounded-xl border border-border bg-bg-panel p-5">
      <h1 class="text-xl font-semibold">{$liveStatus.error ? "Tank level unavailable" : "Waiting for the first tank reading"}</h1>
      <p class="text-sm text-text-muted">Check the sensor connection and confirm the broker and topic in Settings.</p>
      <div class="flex flex-wrap gap-4 text-sm text-brand-blue-2">
        <a href="/mqtt">Check system health</a>
        <a href="/settings">Open settings</a>
      </div>
    </section>
  {/if}
  <div class="grid min-w-0 gap-4 lg:grid-cols-2">
    <HeroTrends size="tile" />
    <PriceTile target={summary?.trigger_ppl} />
  </div>
</div>
