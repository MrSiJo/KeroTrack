<script lang="ts">
  import { onMount } from "svelte";
  import { pounds, efficiencyRows } from "./periods";

  import BarChart from "$lib/components/BarChart.svelte";
  import HeroCosts from "$lib/components/HeroCosts.svelte";
  import LineChart from "$lib/components/LineChart.svelte";
  import StatCard from "$lib/components/StatCard.svelte";
  import { api, ApiError } from "$lib/api";
  import type { Reading } from "$lib/types/api";

  type Period = {
    start_date?: string;
    end_date?: string;
    days?: number;
    total_consumption?: number;
    total_cost?: number;
    daily_cost?: number;
    refill_amount_liters?: number;
    refill_ppl?: number;
    refill_cost?: number;
    cost_per_hdd?: number;
    consumption_per_hdd?: number;
    total_hdd?: number;
    used_actual_cost?: boolean | number | null;
    [k: string]: unknown;
  };

  type LinePoint = { x: string | number; y1: number; y2?: number };
  type BarPoint = { x: string | number; y: number; anomaly?: boolean };

  let summary = $state<Record<string, unknown> | null>(null);
  let periods = $state<Period[]>([]);
  let pplHistory = $state<LinePoint[]>([]);
  let perPeriodCosts = $state<BarPoint[]>([]);
  let loading = $state(true);
  let efficiency = $derived(efficiencyRows(periods));
  let maxCost = $derived(Math.max(0, ...efficiency.map(p => p.cost ?? 0)));
  let maxLitres = $derived(Math.max(0, ...efficiency.map(p => p.litres ?? 0)));
  let error = $state<string | null>(null);

  function fmtCost(n: unknown): string {
    if (typeof n !== "number" || !Number.isFinite(n)) return "—";
    return n.toFixed(2);
  }

  function isTruthy(v: unknown): boolean {
    if (v === null || v === undefined) return false;
    if (typeof v === "boolean") return v;
    if (typeof v === "number") return v !== 0;
    if (typeof v === "string") {
      const s = v.toLowerCase();
      return s === "true" || s === "1" || s === "yes";
    }
    return false;
  }

  function topQuartileThreshold(values: number[]): number {
    if (values.length === 0) return Number.POSITIVE_INFINITY;
    const sorted = [...values].sort((a, b) => a - b);
    // 75th percentile (nearest-rank)
    const idx = Math.max(0, Math.ceil(0.75 * sorted.length) - 1);
    return sorted[idx];
  }

  function buildPplHistory(items: Reading[]): LinePoint[] {
    const out: LinePoint[] = [];
    for (const r of items) {
      const ppl = r.current_ppl;
      if (typeof ppl !== "number" || !Number.isFinite(ppl)) continue;
      const x = (r.date ?? "").slice(0, 10);
      if (!x) continue;
      out.push({ x, y1: ppl });
    }
    return out;
  }

  function buildPerPeriodCosts(items: Period[]): BarPoint[] {
    const dailyCosts = items
      .map((p) => (typeof p.daily_cost === "number" ? p.daily_cost : null))
      .filter((v): v is number => v !== null && Number.isFinite(v));
    const threshold = topQuartileThreshold(dailyCosts);
    return items
      .filter(
        (p) => typeof p.total_cost === "number" && Number.isFinite(p.total_cost),
      )
      .map((p) => {
        const x = p.end_date ?? p.start_date ?? "";
        const y = Number(p.total_cost);
        const dc = typeof p.daily_cost === "number" ? p.daily_cost : -Infinity;
        return { x, y, anomaly: dc >= threshold } as BarPoint;
      });
  }

  onMount(async () => {
    try {
      summary = await api.costsSummary();
    } catch (err) {
      const msg = (err as Error).message;
      if (!(err instanceof ApiError && err.status === 404)) error = msg;
    }
    try {
      const p = await api.costPeriods();
      periods = (p.items ?? []) as Period[];
      perPeriodCosts = buildPerPeriodCosts([...periods].reverse());
    } catch (err) {
      error = (err as Error).message;
    }
    try {
      // Last 12 months of readings — `order: asc` from a since-filter
      // gives chronological order with the freshest values at the right.
      const since = new Date();
      since.setUTCDate(since.getUTCDate() - 365);
      const r = await api.readings({
        limit: 25000,
        order: "asc",
        since: `${since.toISOString().slice(0, 10)} 00:00:00`,
      });
      pplHistory = buildPplHistory(r.items ?? []);
    } catch (err) {
      // Non-fatal — leave empty state.
      const msg = (err as Error).message;
      if (!error) error = msg;
    }
    loading = false;
  });
</script>

<div class="space-y-6">
  <h1 class="text-xl font-semibold">Heating oil costs</h1>
  {#if error}
    <p role="alert" class="text-sm text-brand-red">Some costs could not be loaded. {error}</p>
  {/if}
  {#if periods.length}
    <HeroCosts latest={periods[0]} previous={periods[1]} />
  {/if}
  {#if summary && summary.avg_daily_cost != null}
    <section class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <StatCard
        label="Average daily"
        value={pounds(summary.avg_daily_cost)}
      />
      <StatCard
        label="Average monthly"
        value={pounds(summary.avg_monthly_cost)}
      />
      <StatCard
        label="Average annual"
        value={pounds(summary.avg_annual_cost)}
      />
      <StatCard
        label="Refill periods"
        value={String(summary.total_refill_periods ?? "—")}
      />
    </section>
  {:else if loading}
    <p class="text-sm text-text-muted">Loading cost history…</p>
  {:else if !error}
    <p class="text-sm text-text-muted">
      Cost averages need readings between two refills and a price for the oil.
      <a class="text-brand-blue underline" href="/records">Check your refill history</a>
    </p>
  {/if}

  <!-- 1. PPL history -->
  <section class="rounded-lg border border-border bg-bg-panel">
    <header class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-border px-4 py-3">
      <h2 class="text-sm font-semibold">Oil price in pence per litre</h2>
      <span class="text-xs text-text-muted">last 12 months</span>
    </header>
    <div class="p-3">
      {#if pplHistory.length > 0}
        <LineChart data={pplHistory} y1Label="p/L" height="280px" />
      {:else}
        <p class="px-2 py-4 text-center text-sm text-text-muted">
          {#if loading}Loading prices…{:else}
            This chart needs tank readings with a recorded oil price.
            <a class="text-brand-blue underline" href="/buying">Check supplier prices</a>
          {/if}
        </p>
      {/if}
    </div>
  </section>

  <!-- 2. Cost between refills -->
  <section class="rounded-lg border border-border bg-bg-panel">
    <header class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-border px-4 py-3">
      <h2 class="text-sm font-semibold">Cost between refills</h2>
      <span class="text-xs text-text-muted">
        Amber marks the highest quarter by daily cost
      </span>
    </header>
    <div class="p-3">
      {#if perPeriodCosts.length > 0}
        <BarChart data={perPeriodCosts} yLabel="Total £" height="280px" />
      {:else}
        <p class="px-2 py-4 text-center text-sm text-text-muted">
          {loading ? "Loading refill periods…" : "Costs appear when the next refill closes a period with pricing data."}
        </p>
      {/if}
    </div>
  </section>

  <!-- 3. Energy efficiency comparison -->
  <section class="rounded-lg border border-border bg-bg-panel">
    <header class="border-b border-border px-4 py-3">
      <h2 class="text-sm font-semibold">Weather-adjusted costs and usage</h2>
      <p class="mt-1 text-sm text-text-muted">
        Heating degree days measure how cold it was. Compare cost and oil used per degree day across refill periods.
      </p>
    </header>
    {#if efficiency.length}
      <div class="grid grid-cols-[auto_1fr_1fr] gap-3 p-4 text-sm">
        <span>Period end</span><span>Cost (£)</span><span>Oil (L)</span>
        {#each efficiency as row}
          <span class="text-text-muted">{row.date}</span>
          {#each [{ value: row.cost, max: maxCost, colour: "bg-blue-500" }, { value: row.litres, max: maxLitres, colour: "bg-teal-500" }] as metric}
            <div>
              {fmtCost(metric.value)}
              {#if metric.value != null}
                <div class="mt-1 h-1.5 rounded-sm bg-bg-elev">
                  <div class={`h-full rounded-sm ${metric.colour}`} style:width={`${metric.max ? metric.value / metric.max * 100 : 0}%`}></div>
                </div>
              {/if}
            </div>
          {/each}
        {/each}
      </div>
    {:else}
      <p class="p-4 text-sm text-text-muted">{loading ? "Loading comparisons…" : "This comparison needs weather data for a completed refill period."}</p>
    {/if}
  </section>

  {#if periods.length}
    <div class="rounded-lg border border-border bg-bg-panel">
      <header class="border-b border-border px-4 py-2 text-sm font-semibold">
        Refill periods
      </header>
      <div class="overflow-x-auto">
        <table class="w-full text-sm tabular">
          <thead class="bg-bg-elev text-xs text-text-label">
            <tr>
              <th class="px-3 py-2 text-left">Start</th>
              <th class="px-3 py-2 text-left">End</th>
              <th class="px-3 py-2 text-right">Days</th>
              <th class="px-3 py-2 text-right">Litres</th>
              <th class="px-3 py-2 text-right">Cost £</th>
              <th class="px-3 py-2 text-right">Daily £</th>
              <th class="px-3 py-2 text-right">Pence/L</th>
              <th class="px-3 py-2 text-left">Source</th>
            </tr>
          </thead>
          <tbody>
            {#each periods as p}
              <tr class="border-t border-border">
                <td class="px-3 py-1.5 font-mono text-xs">{p.start_date}</td>
                <td class="px-3 py-1.5 font-mono text-xs">{p.end_date}</td>
                <td class="px-3 py-1.5 text-right font-mono">{p.days ?? "—"}</td>
                <td class="px-3 py-1.5 text-right font-mono"
                  >{fmtCost(p.total_consumption)}</td
                >
                <td class="px-3 py-1.5 text-right font-mono">{fmtCost(p.total_cost)}</td>
                <td class="px-3 py-1.5 text-right font-mono">{fmtCost(p.daily_cost)}</td>
                <td class="px-3 py-1.5 text-right font-mono">{fmtCost(p.refill_ppl)}</td>
                <td class="px-3 py-1.5 text-xs">
                  {#if isTruthy(p.used_actual_cost)}
                    <span
                      class="inline-flex items-center gap-1 rounded-sm border border-brand-emerald/40 bg-brand-emerald/10 px-1.5 py-0.5 text-[10px] font-medium text-brand-emerald"
                      title="Cost calculated from invoiced refill amount"
                    >
                      <span aria-hidden="true">✓</span> invoiced
                    </span>
                  {:else}
                    {p.used_actual_cost == null ? "—" : "Estimated"}
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>
  {/if}
</div>
