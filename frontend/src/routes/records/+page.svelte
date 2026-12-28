<script lang="ts">
  import { onMount } from "svelte";

  import HeroRecords from "$lib/components/HeroRecords.svelte";
  import { rangeStart, numberFilter as num } from "./filters";
  import { formatStamp } from "$lib/countdown";
  import { api } from "$lib/api";
  import type { Reading } from "$lib/types/api";

  type TriState = "any" | "y" | "n";

  let items = $state<Reading[]>([]);
  let total = $state(0);
  let limit = $state(100);
  let offset = $state(0);
  let loading = $state(false);
  let error = $state<string | null>(null);

  // Server-side filters
  let sinceLocal = $state("");
  let untilLocal = $state("");

  // Client-side filters
  let litresMin = $state<number>();
  let litresMax = $state<number>();
  let pctMin = $state<number>();
  let pctMax = $state<number>();
  let usedMin = $state<number>();
  let usedMax = $state<number>();
  let tempMin = $state<number>();
  let tempMax = $state<number>();
  let refillFilter = $state<TriState>("any");
  let leakFilter = $state<TriState>("any");

  function localToApi(v: string, end = false): string | undefined {
    // datetime-local gives "YYYY-MM-DDTHH:MM" in user's local zone.
    // The API accepts "YYYY-MM-DD HH:MM:SS" strings (ambiguous about
    // timezone). Convert by replacing T with space and including the full end minute.
    if (!v) return undefined;
    const cleaned = v.replace("T", " ");
    return cleaned.length === 16 ? `${cleaned}:${end ? "59" : "00"}` : cleaned;
  }

  let range = $state<number | null>(0);
  let request = 0;
  let timelineVersion = $state(0);
  function chooseRange(days: number) {
    range = days;
    sinceLocal = rangeStart(days);
    untilLocal = "";
    offset = 0;
    void refresh();
  }

  async function refresh() {
    const current = ++request;
    loading = true;
    error = null;
    try {
      const resp = await api.readings({
        limit,
        offset,
        order: "desc",
        since: localToApi(sinceLocal),
        until: localToApi(untilLocal, true),
      });
      if (current !== request) return;
      items = resp.items;
      total = resp.total;
    } catch (err) {
      if (current !== request) return;
      items = [];
      total = 0;
      error = (err as Error).message;
    } finally {
      if (current === request) loading = false;
    }
  }

  onMount(refresh);

  function next() {
    if (offset + limit < total) {
      offset = offset + limit;
      void refresh();
    }
  }
  function prev() {
    if (offset > 0) {
      offset = Math.max(0, offset - limit);
      void refresh();
    }
  }

  async function del(date: string) {
    if (!confirm(`Delete reading at ${date}?`)) return;
    try {
      await api.deleteReading(date);
      timelineVersion++;
      if (items.length === 1 && offset > 0) offset = Math.max(0, offset - limit);
      await refresh();
    } catch (err) {
      error = (err as Error).message;
    }
  }

  function applyServerFilters() {
    range = null;
    offset = 0;
    void refresh();
  }

  function clearFilters() {
    range = 0;
    sinceLocal = "";
    untilLocal = "";
    litresMin = undefined;
    litresMax = undefined;
    pctMin = undefined;
    pctMax = undefined;
    usedMin = undefined;
    usedMax = undefined;
    tempMin = undefined;
    tempMax = undefined;
    refillFilter = "any";
    leakFilter = "any";
    offset = 0;
    void refresh();
  }

  function inRange(v: number | null | undefined, lo: number | null, hi: number | null): boolean {
    if (v == null) return lo == null && hi == null;
    if (lo != null && v < lo) return false;
    if (hi != null && v > hi) return false;
    return true;
  }

  let displayed = $derived(() => {
    const lMin = num(litresMin);
    const lMax = num(litresMax);
    const pMin = num(pctMin);
    const pMax = num(pctMax);
    const uMin = num(usedMin);
    const uMax = num(usedMax);
    const tMin = num(tempMin);
    const tMax = num(tempMax);
    return items.filter((r) => {
      if (!inRange(r.litres_remaining ?? null, lMin, lMax)) return false;
      if (!inRange(r.percentage_remaining ?? null, pMin, pMax)) return false;
      if (!inRange(r.litres_used_since_last ?? null, uMin, uMax)) return false;
      if (!inRange(r.temperature ?? null, tMin, tMax)) return false;
      if (refillFilter !== "any" && (r.refill_detected ?? "n") !== refillFilter) return false;
      if (leakFilter !== "any" && (r.leak_detected ?? "n") !== leakFilter) return false;
      return true;
    });
  });

  let clientFiltersActive = $derived(
    [litresMin, litresMax, pctMin, pctMax, usedMin, usedMax, tempMin, tempMax].some(v => v != null) ||
      refillFilter !== "any" ||
      leakFilter !== "any",
  );
</script>

<div class="space-y-4">
  <h1 class="text-xl font-semibold">Reading history</h1>
  {#key timelineVersion}<HeroRecords size="full" />{/key}

  <div class="flex flex-wrap items-center gap-2">
    {#each [[0, "All dates"], [1, "Today"], [7, "7 days"], [30, "30 days"]] as [days, label]}
      <button class="min-h-10 rounded-lg border border-border px-3 text-sm aria-pressed:border-brand-blue aria-pressed:bg-bg-elev"
        aria-pressed={range === days} onclick={() => chooseRange(Number(days))}>{label}</button>
    {/each}
    {#if clientFiltersActive || sinceLocal || untilLocal}
      <button class="min-h-10 text-sm underline" onclick={clearFilters}>Clear filters</button>
    {/if}
  </div>

  <details class="rounded-lg border border-border bg-bg-panel px-4">
    <summary class="cursor-pointer py-3 text-sm font-medium">Filters {clientFiltersActive || range === null ? "· active" : ""}</summary>
    <p class="mb-3 text-sm text-text-muted">Dates apply to all readings. Other filters search this page only.</p>
    <div class="grid grid-cols-1 gap-3 pb-4 sm:grid-cols-2 xl:grid-cols-4">
      <label class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        From
        <input
          type="datetime-local"
          class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text"
          bind:value={sinceLocal}
          onchange={applyServerFilters}
        />
      </label>
      <label class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        To
        <input
          type="datetime-local"
          class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text"
          bind:value={untilLocal}
          onchange={applyServerFilters}
        />
      </label>
      <div class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        Litres
        <div class="flex gap-1">
          <input type="number" placeholder="min" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Minimum litres remaining" bind:value={litresMin} />
          <input type="number" placeholder="max" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Maximum litres remaining" bind:value={litresMax} />
        </div>
      </div>
      <div class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        %
        <div class="flex gap-1">
          <input type="number" placeholder="min" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Minimum percentage remaining" bind:value={pctMin} />
          <input type="number" placeholder="max" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Maximum percentage remaining" bind:value={pctMax} />
        </div>
      </div>
      <div class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        Used
        <div class="flex gap-1">
          <input type="number" placeholder="min" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Minimum litres used" bind:value={usedMin} />
          <input type="number" placeholder="max" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Maximum litres used" bind:value={usedMax} />
        </div>
      </div>
      <div class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        Temp °C
        <div class="flex gap-1">
          <input type="number" placeholder="min" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Minimum temperature" bind:value={tempMin} />
          <input type="number" placeholder="max" class="min-w-0 w-full rounded-sm border border-border bg-bg-elev px-2 py-1 text-xs text-text" step="any" aria-label="Maximum temperature" bind:value={tempMax} />
        </div>
      </div>
      <fieldset class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        <legend>Refill</legend>
        <div class="flex items-center gap-3 text-xs text-text">
          <label class="flex items-center gap-1"><input type="radio" bind:group={refillFilter} value="any" /> any</label>
          <label class="flex items-center gap-1"><input type="radio" bind:group={refillFilter} value="y" /> yes</label>
          <label class="flex items-center gap-1"><input type="radio" bind:group={refillFilter} value="n" /> no</label>
        </div>
      </fieldset>
      <fieldset class="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
        <legend>Leak</legend>
        <div class="flex items-center gap-3 text-xs text-text">
          <label class="flex items-center gap-1"><input type="radio" bind:group={leakFilter} value="any" /> any</label>
          <label class="flex items-center gap-1"><input type="radio" bind:group={leakFilter} value="y" /> yes</label>
          <label class="flex items-center gap-1"><input type="radio" bind:group={leakFilter} value="n" /> no</label>
        </div>
      </fieldset>
    </div>
  </details>

  <div class="rounded-lg border border-border bg-bg-panel">
    <header class="flex items-center justify-between border-b border-border px-4 py-3">
      <h2 class="text-sm font-semibold">Readings</h2>
      <div class="text-xs text-text-muted tabular-nums">
        {#if clientFiltersActive}
          {displayed().length} match{displayed().length === 1 ? "" : "es"} of {items.length} loaded
        {:else}
          {total} rows · showing {total ? offset + 1 : 0}–{Math.min(offset + limit, total)}
        {/if}
      </div>
    </header>

    {#if error}
      <p class="px-4 py-3 text-xs text-brand-red">{error}</p>
    {/if}

    <table class="block w-full text-sm tabular lg:table" aria-label="Readings, newest first">
      <thead class="hidden bg-bg-elev text-text-muted lg:table-header-group">
        <tr>
          <th class="px-4 py-2 text-left">Date</th>
          <th class="px-4 py-2 text-right">Level</th>
          <th class="px-4 py-2 text-right">Used</th>
          <th class="px-4 py-2 text-right">Temperature</th>
          <th class="px-4 py-2 text-left">Events</th>
          <th class="sr-only">Actions</th>
        </tr>
      </thead>
      <tbody class="block lg:table-row-group">
        {#each displayed() as row (row.date + row.id)}
          {@const noise = row.raw_flags?.includes("noise_suppressed")}
          <tr class="grid grid-cols-[1fr_auto] items-center gap-x-2 border-t border-border px-4 py-2 lg:table-row">
            <td class="text-text-muted lg:px-4">{formatStamp(row.date)}</td>
            <td class="font-semibold lg:px-4 lg:text-right">
              {row.litres_remaining == null ? "—" : `${row.litres_remaining.toFixed(1)} L`}
              {#if row.percentage_remaining != null}<span class="text-text-muted"> · {row.percentage_remaining.toFixed(1)}%</span>{/if}
            </td>
            <td class="text-text-muted lg:px-4 lg:text-right">
              <span class="lg:hidden">Used </span>{row.litres_used_since_last == null ? "—" : `${row.litres_used_since_last.toFixed(1)} L`}
            </td>
            <td class="col-start-2 row-start-3 text-right text-text-muted lg:px-4">
              {row.temperature == null ? "—" : `${row.temperature.toFixed(1)} °C`}
            </td>
            <td class="col-span-2 lg:px-4">
              {#if row.refill_detected === "y"}<span class="inline-block rounded-sm bg-emerald-950 px-2 py-1 text-xs text-emerald-100">Refill</span>{/if}
              {#if row.leak_detected === "y"}<span class="inline-block rounded-sm bg-red-950 px-2 py-1 text-xs text-red-100">Possible leak</span>{/if}
              {#if noise}<span class="inline-block rounded-sm bg-amber-950 px-2 py-1 text-xs text-amber-100">Sensor noise · ignored</span>{/if}
              {#if !noise && row.refill_detected !== "y" && row.leak_detected !== "y"}
                <span class="hidden text-text-muted lg:inline">—</span>
              {/if}
            </td>
            <td class="col-start-2 row-start-1 row-end-3 text-right lg:px-3">
              <details class="relative" name="reading-actions">
                <summary class="ml-auto grid size-11 cursor-pointer list-none place-items-center rounded-sm hover:bg-bg-elev" aria-label={`Actions for ${row.date}`}>•••</summary>
                <button class="absolute right-0 top-full z-10 min-h-11 whitespace-nowrap rounded-lg border border-border bg-red-950 px-4 text-red-100 shadow-lg"
                  onclick={(e) => {
                    const details = e.currentTarget.closest("details");
                    if (details) details.open = false;
                    void del(row.date);
                  }}>Delete reading</button>
              </details>
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
    {#if loading}
      <p role="status" class="p-4 text-text-muted">Loading readings…</p>
    {:else if !displayed().length && !error}
      <p class="p-4 text-text-muted">
        {clientFiltersActive ? "No matches on this page. Try another page or clear filters." : sinceLocal || untilLocal ? "No readings for these dates." : "No readings yet."}
      </p>
    {/if}
    <footer class="flex items-center justify-end gap-2 border-t border-border px-4 py-3 text-xs">
      <button
        class="rounded-sm border border-border px-3 py-2 text-sm disabled:opacity-50"
        onclick={prev}
        disabled={offset === 0 || loading}>← Newer</button
      >
      <button
        class="rounded-sm border border-border px-3 py-2 text-sm disabled:opacity-50"
        onclick={next}
        disabled={offset + limit >= total || loading}>Older →</button
      >
    </footer>
  </div>
</div>
