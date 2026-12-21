<script lang="ts">
  type Accent = "teal" | "violet" | "amber" | "slate" | "emerald" | "blue";

  type Props = {
    size: "tile" | "full";
    accent: Accent;
    label: string;
    range?: string;
    headline?: string;
    sub?: string;
    href?: string;
    children?: import("svelte").Snippet;
  };

  let { size, label, range, headline, sub, href, children }: Props =
    $props();

</script>

<section class="relative min-w-0 rounded-xl border border-border bg-bg-panel p-4">
  {#if href && size === "tile"}
    <a class="absolute inset-0 z-10 rounded-xl hover:ring-1 hover:ring-brand-blue" {href} aria-label={label}></a>
  {/if}
  <div class="flex items-baseline justify-between">
    <div class="text-sm font-medium text-text-muted">
      {label}
    </div>
    {#if range}
      <div class="text-xs text-text-subtle">{range}</div>
    {/if}
  </div>
  {#if headline}
    <div class={`mt-1 ${size === "tile" ? "text-xl" : "text-2xl"} font-semibold text-text`}>
      {headline}
    </div>
  {/if}
  <div class={size === "tile" ? "mt-1" : "mt-3"}>
    {@render children?.()}
  </div>
  {#if sub}
    <div class="mt-1 text-xs text-text-subtle">{sub}</div>
  {/if}
</section>
