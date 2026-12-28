<script lang="ts">
  import type * as echarts from "echarts";

  import { theme } from "$lib/stores/theme";
  import { chartStyle } from "./trendChart";
  import { useEchart } from "$lib/charts/echart.svelte";

  type Cell = { date: string; value: number };

  type Props = {
    data: Cell[];
    year: number;
    height?: string;
  };

  let { data, year, height = "200px" }: Props = $props();

  let el: HTMLDivElement | null = $state(null);

  function buildOption(): echarts.EChartsOption {
    const style = chartStyle($theme);
    const cells: [string, number][] = data
      .filter((d) => d && d.date && Number.isFinite(d.value))
      .map((d) => [d.date.slice(0, 10), Number(d.value)]);

    const values = cells.map(([, v]) => v).filter((v) => v > 0);
    const maxV = values.length ? Math.max(...values) : 1;

    return {
      animation: false,
      tooltip: {
        ...style.tooltip,
        trigger: "item",
        formatter: (params: unknown) => {
          const p = params as { value?: [string, number] };
          if (!p.value) return "";
          const [date, value] = p.value;
          return `${date}\n${value.toFixed(2)} L`;
        },
      },
      visualMap: {
        type: "continuous",
        min: 0,
        max: maxV,
        orient: "horizontal",
        left: "center",
        bottom: 0,
        text: [`${maxV.toFixed(1)} L`, "0 L"],
        textStyle: { color: style.text },
        itemHeight: 130,
        itemWidth: 12,
        inRange: { color: ["#0d9488", "#2dd4bf", "#fbbf24", "#f59e0b", "#ef4444"] },
      },
      calendar: {
        top: 24,
        left: 40,
        right: 16,
        cellSize: ["auto", 14],
        range: String(year),
        itemStyle: {
          color: "transparent",
          borderColor: style.grid,
          borderWidth: 1,
        },
        splitLine: { show: false },
        yearLabel: { show: false },
        monthLabel: { nameMap: Array.from("JFMAMJJASOND"), color: style.text, fontSize: 12 },
        dayLabel: { color: style.text, fontSize: 12, firstDay: 1 },
      },
      series: [
        {
          type: "heatmap",
          coordinateSystem: "calendar",
          data: cells,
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
