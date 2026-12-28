<script lang="ts">
  import type * as echarts from "echarts";

  import { theme } from "$lib/stores/theme";
  import { chartDate, chartStyle } from "./trendChart";
  import { useEchart } from "$lib/charts/echart.svelte";

  type Point = { x: string | number; y1: number | null; y2?: number | null };

  type Props = {
    data: Point[];
    y1Label: string;
    y2Label?: string;
    height?: string;
  };

  let { data, y1Label, y2Label, height = "320px" }: Props = $props();

  let el: HTMLDivElement | null = $state(null);

  function buildOption(): echarts.EChartsOption {
    const style = chartStyle($theme);
    const xs = data.map((d) => d.x);
    const y1 = data.map((d) => (d.y1 == null ? null : Number(d.y1)));
    const y2 = data.map((d) => (d.y2 == null ? null : Number(d.y2)));
    const hasY2 = y2Label !== undefined;

    return {
      animation: false,
      tooltip: {
        ...style.tooltip,
        trigger: "axis",
        axisPointer: { type: "line" },
      },
      legend: {
        data: hasY2 ? [y1Label, y2Label!] : [y1Label],
        top: 4,
        left: "center",
        textStyle: { color: style.text },
      },
      grid: { top: 44, right: hasY2 ? 56 : 24, bottom: 36, left: 56 },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: xs as (string | number)[],
        axisLabel: { ...style.axis.axisLabel, formatter: chartDate },
      },
      yAxis: hasY2
        ? [
            { type: "value", ...style.axis, axisLabel: { ...style.axis.axisLabel, color: style.blue }, scale: true },
            { type: "value", ...style.axis, axisLabel: { ...style.axis.axisLabel, color: style.teal }, splitLine: { show: false }, scale: true },
          ]
        : [{ type: "value", ...style.axis, axisLabel: { ...style.axis.axisLabel, color: style.blue }, scale: true }],
      series: hasY2
        ? [
            {
              name: y1Label,
              type: "line",
              data: y1,
              smooth: true,
              showSymbol: false,
              yAxisIndex: 0,
              lineStyle: { color: style.blue, width: 2 },
              itemStyle: { color: style.blue },
            },
            {
              name: y2Label!,
              type: "line",
              data: y2,
              smooth: true,
              showSymbol: false,
              yAxisIndex: 1,
              lineStyle: { color: style.teal, width: 2 },
              itemStyle: { color: style.teal },
            },
          ]
        : [
            {
              name: y1Label,
              type: "line",
              data: y1,
              smooth: true,
              showSymbol: false,
              lineStyle: { color: style.blue, width: 2 },
              itemStyle: { color: style.blue },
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
