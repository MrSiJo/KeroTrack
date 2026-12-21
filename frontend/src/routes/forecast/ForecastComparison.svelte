<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "$lib/api";
  import { formatDate } from "$lib/countdown";
  import type { ForecastComparison } from "$lib/types/api";

  let data = $state<ForecastComparison | null>(null);
  let failed = $state(false);
  let days = $state(7);
  let horizon = $derived(data?.horizons?.find(h => h.days === days));

  onMount(() => {
    api.getForecastComparison().then(result => { data = result; })
      .catch(() => { failed = true; });
  });

  function litres(n: number | null, signed = false) {
    if (n == null) return "—";
    return (signed && n > 0 ? "+" : "") + n.toFixed(1) + " L";
  }
</script>

{#if failed}
  <p class="text-sm text-text-muted">Forecast comparison unavailable.</p>
{:else if data?.enabled}
  <section aria-labelledby="comparison-heading" class="space-y-2 text-sm">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2 id="comparison-heading" class="font-semibold">Forecast comparison</h2>
      {#if data.latest}
        <span class="text-xs text-text-muted">Issued {formatDate(data.latest.date)}</span>
      {/if}
    </div>
    <div class="space-y-4 rounded-lg border border-border bg-bg-panel p-4">
      <p class="text-text-muted">The hybrid model is on trial. Buying advice still uses your existing forecast.</p>
      {#if data.latest && horizon}
        {#if data.latest.mode === "fallback"}
          <p class="border-l-2 border-brand-amber pl-2">Fallback forecast · {data.latest.reason || "Weather model unavailable"}</p>
        {/if}
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex rounded-lg border border-border bg-bg-page p-1" role="group" aria-label="Forecast period">
            {#each data.horizons as h}
              <button type="button" aria-pressed={h.days === days} onclick={() => days = h.days}
                class="rounded-md px-3 py-2 text-xs font-medium text-text-muted hover:text-text aria-pressed:bg-bg-elev aria-pressed:text-text">
                {h.days} days
              </button>
            {/each}
          </div>
          <span class="text-xs text-text-muted">{horizon.count} scored · {horizon.pending} pending · {horizon.excluded} excluded</span>
        </div>
        <table class="tabular w-full text-right text-xs sm:text-sm">
          <thead>
            <tr class="text-text-muted">
              <th class="text-left font-normal">Model</th>
              <th><span class="mr-1 inline-block size-2 rounded-full bg-brand-blue"></span>Normal</th>
              <th><span class="mr-1 inline-block size-2 rounded-full bg-brand-teal"></span>Hybrid</th>
            </tr>
          </thead>
          <tbody>
            <tr class="border-b border-border">
              <th class="py-2 text-left font-normal">Predicted use</th>
              <td class="text-base font-semibold">{litres(horizon.current_l)}</td>
              <td class="text-base font-semibold">{litres(horizon.hybrid_l)}</td>
            </tr>
            {#if horizon.count}
              <tr>
                <th class="py-2 text-left font-normal">Mean absolute error</th>
                <td>{litres(horizon.current_mae)}</td>
                <td>{litres(horizon.hybrid_mae)}</td>
              </tr>
              <tr>
                <th class="pb-2 text-left font-normal">Average bias</th>
                <td>{litres(horizon.current_bias, true)}</td>
                <td>{litres(horizon.hybrid_bias, true)}</td>
              </tr>
            {/if}
            <tr class="border-t border-border text-text-muted">
              <th class="pt-2 text-left font-normal">Reserve reached</th>
              <td class="pt-2">{formatDate(data.latest.current_run_out)}</td>
              <td class="pt-2">{formatDate(data.latest.hybrid_run_out)}</td>
            </tr>
          </tbody>
        </table>
        <p class="text-xs text-text-muted">
          {#if horizon.count}
            Lower error is better. Positive bias means predicted use exceeded measured use.
          {:else}
            No scored forecasts yet. Each pair needs {days} days of reliable tank readings.
          {/if}
        </p>
        {#if data.history.length}
          <details class="border-t border-border pt-3">
            <summary class="cursor-pointer font-medium">Recent 7-day forecasts</summary>
            <table class="tabular mt-3 w-full text-right text-xs sm:text-sm">
              <thead>
                <tr class="text-text-muted"><th class="text-left">Issued</th><th>Normal</th><th>Hybrid</th><th>Actual</th></tr>
              </thead>
              <tbody>
                {#each data.history as row}
                  <tr class="border-t border-border">
                    <th class="py-2 text-left font-normal">{formatDate(row.date)}</th>
                    <td>{litres(row.current_l)}</td>
                    <td>{litres(row.hybrid_l)}</td>
                    <td>{row.actual_l == null ? row.status.replaceAll("_", " ") : litres(row.actual_l)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </details>
        {/if}
      {:else}
        <p class="text-text-muted">Waiting for the first pair of forecasts.</p>
      {/if}
    </div>
  </section>
{/if}
