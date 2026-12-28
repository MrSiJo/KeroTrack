<script lang="ts">
  import type * as echarts from "echarts";

  import { theme } from "$lib/stores/theme";
  import { barValue, chartDate, chartStyle } from "./trendChart";
  import { useEchart } from "$lib/charts/echart.svelte";

  type Bar = { x: string | number; y: number; anomaly?: boolean };

  type Props = {
    data: Bar[];
    yLabel: string;
    height?: string;
  };

  let { data, yLabel, height = "320px" }: Props = $props();

  let el: HTMLDivElement | null = $state(null);

  function buildOption(): echarts.EChartsOption {
    const style = chartStyle($theme);
    const xs = data.map((d) => d.x);
    const series = data.map((d) => ({
      value: Number(d.y) || 0,
      itemStyle: {
        color: d.anomaly ? style.amber : style.blue,
      },
    }));

    return {
      animation: false,
      tooltip: {
        ...style.tooltip,
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (val: unknown) => barValue(val, yLabel),
      },
      grid: { top: 36, right: 24, bottom: 36, left: 56 },
      xAxis: {
        type: "category",
        data: xs as (string | number)[],
        axisLabel: { ...style.axis.axisLabel, formatter: chartDate },
      },
      yAxis: { ...style.axis, type: "value", name: yLabel, scale: false },
      series: [
        {
          type: "bar",
          data: series,
          barMaxWidth: 24,
        },
      ],
    };
  }

  useEchart(
    () => el,
    buildOption,
  );
</script>

{#if !data || data.length === 0}
  <div
    class="flex items-center justify-center rounded-sm border border-border bg-bg-panel text-xs text-text-subtle"
    style="height: {height};"
  >
    No data yet
  </div>
{:else}
  <div bind:this={el} style="width: 100%; height: {height};"></div>
{/if}
