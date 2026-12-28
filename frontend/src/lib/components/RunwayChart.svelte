<script lang="ts">
  import type * as echarts from "echarts";

  import { theme } from "$lib/stores/theme";
  import { scenarioLabel } from "$lib/buying";
  import { useEchart } from "$lib/charts/echart.svelte";
  import type { BuyingScenario } from "$lib/types/api";

  type Props = {
    scenarios: [string, BuyingScenario][];
    reserve: number;
    active: string;
    height?: string;
  };

  let { scenarios, reserve, active, height = "320px" }: Props = $props();

  let el: HTMLDivElement | null = $state(null);

  function buildOption(): echarts.EChartsOption {
    const light = $theme === "light";
    const text = light ? "#475569" : "#cbd5e1";
    const colours = light ? ["#1d4ed8", "#0f766e", "#7e22ce"] : ["#60a5fa", "#2dd4bf", "#c4b5fd"];
    const series = scenarios.map(([key, sc], i): echarts.LineSeriesOption => {
      const primary = key === active;
      const colour = colours[i % colours.length];
      return {
        name: scenarioLabel(key),
        type: "line",
        showSymbol: false,
        data: sc.series,
        lineStyle: { color: colour, width: primary ? 3 : 2, type: primary ? "solid" : "dashed" },
        itemStyle: { color: colour },
        markLine: i === 0 ? {
          symbol: "none",
          silent: true,
          data: [
            {
              yAxis: reserve,
              label: { formatter: `Reserve ${reserve} L`, color: text, position: "insideEndTop" },
              lineStyle: { color: light ? "#be123c" : "#fb7185", type: "dashed" },
            },
            ...(primary && sc.order_by ? [{
              xAxis: sc.order_by,
              label: { formatter: "Order by", color: text, position: "end" as const },
              lineStyle: { color: colour, type: "dotted" as const },
            }] : []),
          ],
        } : undefined,
      };
    });
    return {
      animation: false,
      tooltip: { trigger: "axis", confine: true, renderMode: "richText" },
      legend: { bottom: 0, type: "scroll", textStyle: { color: text }, pageTextStyle: { color: text }, itemWidth: 16, selectedMode: false },
      grid: { top: 34, right: 26, bottom: 64, left: 56 },
      xAxis: { type: "time", splitNumber: 4, axisLabel: { color: text, hideOverlap: true, formatter: "{d} {MMM}" } },
      yAxis: {
        type: "value", min: 0,
        axisLabel: { color: text, formatter: "{value} L" },
        splitLine: { lineStyle: { color: light ? "#e2e8f0" : "#334155" } },
      },
      series,
    };
  }
  useEchart(() => el, buildOption);
</script>

{#if !scenarios.length}
  <div
    class="flex items-center justify-center rounded-sm border border-border bg-bg-panel text-xs text-text-subtle"
    style="min-height: 6rem;"
  >
    Waiting for a tank projection. Check the latest sensor reading and forecast settings.
  </div>
{:else}
  <div bind:this={el} style="width: 100%; height: {height};"></div>
{/if}
