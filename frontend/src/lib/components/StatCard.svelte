<script lang="ts">
  type Props = {
    label: string;
    value: string;
    unit?: string;
    sub?: string;
    tone?: "default" | "amber" | "red" | "emerald";
    compact?: boolean;
  };
  let {
    label,
    value,
    unit = "",
    sub = "",
    tone = "default",
    compact = false,
  }: Props = $props();

  const toneClass: Record<string, string> = {
    default: "text-text",
    amber: "text-brand-amber",
    red: "text-brand-red",
    emerald: "text-brand-emerald",
  };
</script>

<div
  class={`rounded-lg border border-border bg-bg-panel ${compact ? "px-3 py-2" : "px-4 py-3"}`}
>
  <div class="text-xs font-medium text-text-label sm:text-sm">{label}</div>
  <div class="mt-1 flex flex-wrap items-baseline gap-1">
    <span class={`min-w-0 [overflow-wrap:anywhere] ${compact ? "text-lg" : "text-xl sm:text-2xl"} font-semibold ${toneClass[tone]}`}>
      {value}
    </span>
    {#if unit}<span class="text-xs text-text-muted">{unit}</span>{/if}
  </div>
  {#if sub}<div class="mt-0.5 text-[11px] text-text-subtle">{sub}</div>{/if}
</div>
