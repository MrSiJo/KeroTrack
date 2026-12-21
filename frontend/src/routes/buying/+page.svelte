<script lang="ts">
  import { onMount } from "svelte";

  import { api } from "$lib/api";
  import {
    fixed,
    formatAge,
    formatGBP,
    formatPpl,
    supplierName,
    allInPpl,
  } from "$lib/buying";
  import {
    formatDate,
    groupQuotesBySupplier,
    trendSentence,
    hasEnoughHistory,
    priceSummary,
    quoteDayCount,
  } from "$lib/countdown";
  import OrderCountdown from "$lib/components/OrderCountdown.svelte";
  import PriceHistoryChart from "$lib/components/PriceHistoryChart.svelte";
  import { settings } from "$lib/stores/settings";
  import type { BuyingQuote, BuyingSummary } from "$lib/types/api";

  const MIN_CHART_DAYS = 14;

  let summary = $state<BuyingSummary | null>(null);
  let history = $state<BuyingQuote[]>([]);
  let error = $state<string | null>(null);
  let loading = $state(true);
  let running = $state(false);
  let showAll = $state(false);
  let now = $state(new Date());

  async function load() {
    try {
      const [s, q] = await Promise.all([
        api.getBuyingSummary(),
        api.getBuyingQuotes(90),
      ]);
      summary = s;
      history = q.items;
      now = new Date();
      error = null;
    } catch (err) {
      error = (err as Error).message;
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    void load();
    void settings.refresh();
    const timer = setInterval(() => (now = new Date()), 60_000);
    return () => clearInterval(timer);
  });

  async function runNow() {
    running = true;
    try {
      summary = await api.runBuying();
      history = (await api.getBuyingQuotes(90)).items;
      now = new Date();
      error = null;
    } catch (err) {
      error = (err as Error).message;
    } finally {
      running = false;
    }
  }

  let grouped = $derived(groupQuotesBySupplier(summary?.quotes ?? []));
  let rows = $derived(
    showAll
      ? [...grouped.primary, ...grouped.others].sort(
          (a, b) =>
            a.supplier.localeCompare(b.supplier) ||
            a.urgent - b.urgent ||
            (a.total_inc_vat ?? Infinity) - (b.total_inc_vat ?? Infinity),
        )
      : grouped.primary,
  );
  let primaryIds = $derived(new Set(grouped.primary.map((r) => r.id)));
  let change = $derived(summary?.context.best_change_30d ?? null);
  let enough = $derived(hasEnoughHistory(history, MIN_CHART_DAYS));
  let days = $derived(quoteDayCount(history));
  let prices = $derived(priceSummary(history));
  // Same basis as the price history: the day's best real price per litre.
  let todayBest = $derived(prices.latestBest);
  let trendText = $derived(
    trendSentence(
      summary?.price_trend,
      summary?.scenarios[summary.active_scenario ?? "normal"]?.order_by ??
        summary?.scenarios.normal?.order_by,
    ),
  );
</script>

<div class="space-y-6">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h1 class="text-lg font-semibold text-text">Oil buying</h1>
    <button
      class="rounded-lg border border-border-strong bg-bg-panel px-4 py-2 text-sm font-medium hover:border-brand-blue disabled:opacity-50"
      disabled={loading || running}
      onclick={runNow}
    >
      {running ? "Checking prices..." : "Check prices now"}
    </button>
  </div>

  {#if error}
    <p role="alert" class="rounded border border-brand-red p-3 text-sm text-brand-red [overflow-wrap:anywhere]">
      Could not load buying data: {error}
    </p>
  {/if}

  {#if loading}
    <p class="text-sm text-text-muted">Loading...</p>
  {:else if summary}
    <!-- 1. The answer -->
    <div>
      <OrderCountdown {summary} />
      {#if trendText}
        <p class="mt-2 text-sm text-text-muted">{trendText}</p>
      {/if}
      <p class="mt-3 text-sm text-text-muted">
        {#if summary.headroom_l != null}
          Room for <strong class="text-text">{fixed(summary.headroom_l, 0)} L</strong> in the tank.
        {:else}
          Available tank space unknown.
        {/if}
        {#if change !== null}
          Best price is {change > 0 ? "up" : change < 0 ? "down" : "unchanged"}
          {change !== 0 ? `${Math.abs(change).toFixed(1)}p ` : ""}on 30 days ago.
        {/if}
        {#if summary.updated_at}
          Updated {formatAge(summary.updated_at, now)}.
        {/if}
        <a href="/forecast" class="inline-block text-brand-blue underline underline-offset-4">View tank forecast</a>
      </p>
    </div>

    <!-- 2. Quotes -->
    <section>
      <div class="mb-3 flex flex-wrap items-center justify-between gap-x-4">
        <h2 class="text-lg font-semibold text-text">Compare supplier quotes</h2>
        {#if grouped.others.length > 0}
          <button
            type="button"
            class="text-sm text-brand-blue underline underline-offset-4"
            aria-expanded={showAll}
            onclick={() => (showAll = !showAll)}
          >
            {showAll ? "Hide other delivery options" : "Show all delivery options"}
          </button>
        {/if}
      </div>
      {#if rows.length === 0}
        <p class="text-sm text-text-muted">No quotes yet. Select “Check prices now” to request supplier prices.</p>
      {:else}
        <ul class="space-y-3 lg:hidden">
          {#each rows as r (r.id)}
            <li class="rounded-lg border border-border bg-bg-panel p-4 text-sm [overflow-wrap:anywhere]">
              <div class="flex items-baseline justify-between gap-3">
                <h3 class="font-semibold">{supplierName(r.supplier)}</h3>
                <span class="shrink-0 text-xs text-text-muted">{formatAge(r.fetched_at, now)}</span>
              </div>
              {#if r.ok}
                <p class="mt-1 text-text-muted">
                  {r.litres == null ? "Volume unknown" : `${r.litres} L`} · {r.delivery_label ?? "Delivery unspecified"}
                  {#if r.urgent}<span class="text-brand-amber"> (faster)</span>{/if}
                </p>
                <div class="mt-3 flex flex-wrap items-baseline justify-between gap-2">
                  <strong class="text-xl">{formatPpl(allInPpl(r))} <span class="text-sm font-normal">per litre</span></strong>
                  <span>{formatGBP(r.total_inc_vat)} total</span>
                </div>
                <p class="mt-1 text-xs text-text-muted">
                  {formatPpl(r.ppl_effective)} per litre ex VAT · Fees {formatGBP(r.fees_inc_vat)}
                </p>
              {:else}
                <p class="mt-2 text-brand-red">Quote unavailable{r.error ? ` · ${r.error}` : ""}</p>
              {/if}
            </li>
          {/each}
        </ul>
        <div class="hidden overflow-x-auto rounded-lg border border-border bg-bg-panel lg:block">
          <table class="w-full text-left text-sm">
            <thead class="text-xs text-text-label">
              <tr>
                <th class="px-3 py-2">Supplier</th>
                <th class="px-3 py-2 text-right">Litres</th>
                <th class="px-3 py-2 text-right" title="Total divided by litres: VAT, delivery and fees included">Per litre</th>
                <th class="px-3 py-2 text-right" title="Per litre with fees included but VAT removed">Ex VAT</th>
                <th class="px-3 py-2">Delivery</th>
                <th class="px-3 py-2 text-right">Fees</th>
                <th class="px-3 py-2 text-right">Total</th>
                <th class="px-3 py-2">Age</th>
              </tr>
            </thead>
            <tbody>
              {#each rows as r (r.id)}
                <tr
                  class="border-t border-border"
                  class:text-text-subtle={!primaryIds.has(r.id)}
                >
                  <td class="px-3 py-1.5">{supplierName(r.supplier)}</td>
                  <td class="px-3 py-1.5 text-right">{r.litres ?? "—"}</td>
                  {#if r.ok}
                    <td class="px-3 py-1.5 text-right font-mono">{formatPpl(allInPpl(r))}</td>
                    <td class="px-3 py-1.5 text-right font-mono text-text-muted">{formatPpl(r.ppl_effective)}</td>
                    <td class="px-3 py-1.5">
                      {r.delivery_label ?? "n/a"}
                      {#if r.urgent}
                        <span class="ml-1 rounded bg-bg-elev px-1.5 py-0.5 text-[10px] text-brand-amber">
                          faster
                        </span>
                      {/if}
                    </td>
                    <td class="px-3 py-1.5 text-right font-mono">{formatGBP(r.fees_inc_vat)}</td>
                    <td class="px-3 py-1.5 text-right font-mono">{formatGBP(r.total_inc_vat)}</td>
                  {:else}
                    <td colspan="5" class="px-3 py-1.5 text-brand-red">
                      Failed{r.error ? `: ${r.error}` : ""}
                    </td>
                  {/if}
                  <td class="px-3 py-1.5 text-xs text-text-muted">{formatAge(r.fetched_at, now)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <p class="mt-3 text-sm text-text-muted">
          The total and price per litre include VAT, delivery and fees. KeroTrack compares this price per litre with your target.
          {#if !showAll && grouped.others.length}Standard delivery is shown where available.{/if}
        </p>
      {/if}
    </section>

    <!-- 3. Price history -->
    <section>
      <h2 class="mb-2 text-lg font-semibold text-text">Price history</h2>
      {#if enough}
        <div class="rounded-lg border border-border bg-bg-panel p-3">
          <p class="mb-2 text-sm text-text-muted">Daily prices in pence per litre including VAT, over the past 90 days. The national index excludes supplier fees.</p>
          <PriceHistoryChart quotes={history} trigger={(summary.trigger_ppl ?? 0) > 0 ? summary.trigger_ppl : null} />
        </div>
      {:else}
        <div class="rounded-lg border border-border bg-bg-panel p-4 text-sm text-text-muted">
          <ul class="space-y-1">
            <li>
              Latest best price per litre
              <span class="font-mono text-text">{formatPpl(todayBest)}</span>
            </li>
            <li>
              National index (VAT added, before supplier fees):
              <span class="font-mono text-text">{formatPpl(prices.latestIndex)}</span>
            </li>
            <li>
              Change since the first quote{prices.firstDate ? ` (${formatDate(prices.firstDate)})` : ""}:
              <span class="font-mono text-text">
                {#if prices.change === null}
                  n/a
                {:else if prices.change === 0}
                  unchanged
                {:else}
                  {prices.change > 0 ? "up" : "down"} {Math.abs(prices.change).toFixed(1)}p
                {/if}
              </span>
            </li>
          </ul>
          <p class="mt-2 text-xs text-text-subtle">
            The chart appears once there are quotes on {MIN_CHART_DAYS} different days
            ({days} so far).
          </p>
        </div>
      {/if}
    </section>
  {/if}
</div>
