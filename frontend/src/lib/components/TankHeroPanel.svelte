<script lang="ts">
  import TankSilhouette from "$lib/components/TankSilhouette.svelte";
  import { displayLitres } from "$lib/consumption";
  import { daysUntil, isoToday, relativeDays } from "$lib/buying";
  import { activeScenario, formatDate, formatStamp } from "$lib/countdown";
  import { liveStatus } from "$lib/stores/liveStatus";
  import { settings } from "$lib/stores/settings";
  import type { BuyingSummary } from "$lib/types/api";

  type Props = {
    /** Runway summary from the dashboard (null while it loads). */
    summary?: BuyingSummary | null;
    /** The dashboard's summary fetch failed. */
    summaryFailed?: boolean;
  };
  let { summary = undefined, summaryFailed = false }: Props = $props();

  function setting(key: string): unknown {
    return $settings.items.find((i) => i.key === key)?.value;
  }

  let reading = $derived($liveStatus.status?.reading);
  let analysis = $derived($liveStatus.status?.analysis);

  let capacity = $derived(Number(setting("tank.capacity_l") ?? 1225));
  let lengthCm = $derived(Number(setting("tank.length_cm") ?? 178.5));
  let heightCm = $derived(Number(setting("tank.height_cm") ?? 137));
  let lowThreshold = $derived(
    Number(setting("alerts.low_level_threshold_pct") ?? 20),
  );

  let pct = $derived(reading?.percentage_remaining ?? null);
  let reserveDate = $derived(activeScenario(summary)?.run_out ?? null);
  let daysRemaining = $derived(daysUntil(reserveDate, isoToday()));
  let cost = $derived(reading?.cost_to_fill?.trim() ? Number(reading.cost_to_fill) : null);
  let average = $derived(analysis?.avg_daily_consumption_l);
</script>

<section aria-label="Tank overview" class="grid items-center gap-5 rounded-xl border border-border bg-bg-panel p-4 sm:grid-cols-[2fr_3fr] sm:p-6 md:grid-cols-1 lg:grid-cols-[2fr_3fr] lg:gap-10">
  <div class="mx-auto w-full min-w-0 max-w-[340px]">
    <TankSilhouette percentage={reading?.stable_percentage_remaining ?? pct} litres={reading ? displayLitres(reading) : null}
      {capacity} bars={reading?.bars_remaining ?? null} {lengthCm} {heightCm} {lowThreshold} />
    {#if reading?.date}
      <p class="mt-2 text-center text-xs text-text-muted">
        {#if reading.stable_litres_remaining != null}
          <span class="block">Smoothed level · up to 24 hours</span>
        {/if}
        {formatStamp(reading.date)}
        {#if reading.bars_remaining != null} · {reading.bars_remaining}/10 bars{/if}
      </p>
    {/if}
  </div>

  <div class="min-w-0 space-y-4">
    {#if reading?.leak_detected === "y"}
      <p class="rounded-sm bg-red-950 px-3 py-2 font-medium text-red-100">Possible leak detected. Check the tank.</p>
    {/if}
    {#if reading?.refill_detected === "y"}
      <p class="rounded-sm bg-emerald-950 px-3 py-2 text-emerald-100">Refill detected</p>
    {/if}
    {#if pct != null && pct <= lowThreshold}
      <p class="rounded-sm px-3 py-2 text-white" class:bg-red-900={pct <= lowThreshold / 2} class:bg-amber-900={pct > lowThreshold / 2}>
        {pct <= lowThreshold / 2 ? "Critical oil level" : "Low oil level"} · Check delivery times
      </p>
    {/if}
    <a href="/forecast" class="block rounded-sm group">
      <div class="text-sm text-text-muted">Estimated reserve date</div>
      <div class="mt-1 flex flex-wrap items-baseline gap-x-3">
        {#if daysRemaining != null}
          <span class="text-3xl font-semibold tracking-tight group-hover:underline lg:text-4xl">{formatDate(reserveDate)}</span>
          <span class="text-text-muted">{relativeDays(daysRemaining)}</span>
        {:else}
          <span>{summaryFailed ? "Forecast unavailable" : summary ? "No date projected" : "Loading forecast…"}</span>
        {/if}
      </div>
      <span class="mt-1 block text-sm text-text-muted group-hover:underline">View forecast →</span>
    </a>
    <div class="grid grid-cols-2 gap-3 border-t border-border pt-4">
      <a href="/trends" class="group rounded-sm">
        <div class="text-sm text-text-muted">Average daily use</div>
        <div class="my-1 text-xl font-semibold sm:text-2xl">{average == null ? "—" : `${average.toFixed(1)} L`}</div>
        <span class="text-sm text-text-muted group-hover:underline">Usage trends →</span>
      </a>
      <a href="/costs" class="group rounded-sm">
        <div class="text-sm text-text-muted">Estimated fill cost</div>
        <div class="my-1 text-xl font-semibold sm:text-2xl">{cost != null && Number.isFinite(cost) ? `£${cost.toFixed(0)}` : "—"}</div>
        <span class="text-sm text-text-muted group-hover:underline">{reading?.current_ppl != null ? `${reading.current_ppl.toFixed(2)}p/L` : "View costs"} →</span>
      </a>
    </div>
  </div>
</section>
