<script lang="ts">
  import { onMount } from "svelte";
  import * as echarts from "echarts";
  import HeroShell from "$lib/components/HeroShell.svelte";
  import { KEROTRACK_DARK_THEME } from "$lib/charts/theme";
  import { displayLitres, netUse, trusted } from "$lib/consumption";
  import { theme } from "$lib/stores/theme";
  import { api } from "$lib/api";
  import type { Reading } from "$lib/types/api";

  type Props = { size: "tile" | "full"; samples?: Reading[]; days?: number };
  let { size, samples, days = 30 }: Props = $props();

  let chartEl = $state<HTMLDivElement | null>(null);
  let chart: echarts.ECharts | null = null;
  let fetched = $state<Reading[]>([]);
  let readings = $derived(samples ?? fetched);
  let consumed = $derived(netUse(readings));
  let refills = $derived(readings.filter(r => r.refill_detected === "y").length);
  let elapsed = $derived(readings.length > 1
    ? (Date.parse(readings[readings.length - 1].date.replace(" ", "T")) -
       Date.parse(readings[0].date.replace(" ", "T"))) / 86400000
    : 0);
  let average = $derived(consumed != null && elapsed >= 1 ? (consumed / elapsed).toFixed(1) : null);

  function isoDaysAgo(days: number): string {
    const d = new Date();
    d.setUTCDate(d.getUTCDate() - days);
    return d.toISOString().slice(0, 10);
  }

  onMount(async () => {
    if (samples !== undefined) return;
    try {
      const resp = await api.readings({
        since: `${isoDaysAgo(30)} 00:00:00`,
        order: "asc",
        limit: 25000,
      });
      fetched = resp.items.filter(trusted);
    } catch {
      fetched = [];
    }
  });

  $effect(() => {
    if (!chartEl || readings.length === 0) return;
    chart ??= echarts.init(chartEl, KEROTRACK_DARK_THEME, { renderer: "svg" });
    const points = readings.map((r) => [r.date, displayLitres(r)]);
    const refillPoints = readings
      .filter((r) => r.refill_detected === "y")
      .map((r) => [r.date, displayLitres(r)]);
    chart.setOption({
      grid: { left: 0, right: 0, top: 4, bottom: 0 },
      xAxis: { type: "time", show: false },
      yAxis: { type: "value", show: false, scale: true },
      series: [
        {
          type: "line",
          showSymbol: false,
          smooth: true,
          lineStyle: { color: $theme === "light" ? "#0f766e" : "#2dd4bf", width: 1.5 },
          areaStyle: {
            color: {
              type: "linear",
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: "rgba(45,212,191,0.35)" },
                { offset: 1, color: "rgba(45,212,191,0)" },
              ],
            },
          },
          data: points,
        },
        {
          type: "scatter",
          symbolSize: 8,
          itemStyle: { color: "#10b981" },
          data: refillPoints,
        },
      ],
    });
    const observer = new ResizeObserver(() => chart?.resize());
    observer.observe(chartEl);
    return () => {
      observer.disconnect();
      chart?.dispose();
      chart = null;
    };
  });
</script>

<HeroShell
  {size}
  accent="teal"
  label="Oil consumption"
  range={`${days} days`}
  headline={consumed == null ? "Waiting for readings" : `${Math.round(consumed)} L used`}
  sub={`${refills} refill${refills === 1 ? "" : "s"}${average ? " · " + average + " L/day" : ""} · Tank level over time`}
  href="/trends"
>
  <div bind:this={chartEl} class={size === "tile" ? "h-16 w-full" : "h-[100px] w-full"}></div>
</HeroShell>
