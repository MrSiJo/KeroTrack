<script lang="ts">
  import type * as echarts from "echarts";

  import { priceHistory } from "$lib/buying";
  import { useEchart } from "$lib/charts/echart.svelte";
  import { theme } from "$lib/stores/theme";
  import type { BuyingQuote } from "$lib/types/api";

  type Props = {
    quotes: BuyingQuote[];
    trigger: number | null;
    height?: string;
  };

  let { quotes, trigger, height = "300px" }: Props = $props();

  let el: HTMLDivElement | null = $state(null);

  let hist = $derived(priceHistory(quotes));
  let hasData = $derived(hist.index.length > 0 || hist.best.length > 0);

  function buildOption(): echarts.EChartsOption {
    const light = $theme === "light";
    const axis = light ? "#475569" : "#b5c3d6";
    const local = light ? "#047857" : "#2dd4bf";
    const target = light ? "#92400e" : "#fbbf24";
    const best: echarts.LineSeriesOption = {
      name: "Local best",
      type: "line",
      showSymbol: true,
      symbolSize: 5,
      data: hist.best,
      lineStyle: { color: local, width: 2 },
      itemStyle: { color: local },
    };
    if (trigger != null) {
      best.markLine = {
        symbol: "none",
        silent: true,
        data: [
          {
            yAxis: trigger,
            label: { formatter: `Target ${trigger.toFixed(1)}p`, position: "insideEndTop", color: target },
            lineStyle: { color: target, type: "dashed" },
          },
        ],
      };
    }
    return {
      animation: false,
      tooltip: { trigger: "axis", confine: true },
      legend: { type: "scroll", top: 4, left: "center", itemWidth: 16, textStyle: { color: axis } },
      grid: { top: 48, right: 12, bottom: 36, left: 48 },
      xAxis: { type: "time", axisLabel: { hideOverlap: true, color: axis } },
      yAxis: {
        type: "value", scale: true, axisLabel: { color: axis },
        splitLine: { lineStyle: { color: light ? "#e2e8f0" : "#334155" } },
        min: ({ min }) => Math.min(trigger ?? min, min) - 0.5,
        max: ({ max }) => Math.max(trigger ?? max, max) + 0.5,
      },
      series: [
        {
          name: "National",
          type: "line",
          // The index is polled less often than quotes; with few points a
          // bare line can vanish, so draw its symbols.
          showSymbol: hist.index.length < 60,
          symbolSize: 5,
          data: hist.index,
          lineStyle: { color: "#3b82f6", width: 2 },
          itemStyle: { color: "#3b82f6" },
        },
        best,
      ],
    };
  }

  useEchart(() => el, buildOption);
</script>

{#if !hasData}
  <div
    class="flex items-center justify-center rounded-sm border border-border bg-bg-panel text-xs text-text-subtle"
    style="height: {height};"
  >
    No price history yet
  </div>
{:else}
  <div bind:this={el} style="width: 100%; height: {height};"></div>
{/if}
