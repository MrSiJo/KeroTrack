<script lang="ts">
  import { page } from "$app/state";
  import { auth } from "$lib/stores/auth";

  const primary = [
    { href: "/", label: "Home", chord: "g d", icon: "M3 10 12 3l9 7v11h-6v-7H9v7H3Z" },
    { href: "/forecast", label: "Forecast", chord: "g f", icon: "M3 3v18h18M6 8l5 4 4-3 6 7m-5 0h5v-5" },
    { href: "/buying", label: "Buying", chord: "g b", icon: "M3 3h3l3 12h10l2-9H7M10 20a1 1 0 1 1-2 0 1 1 0 0 1 2 0m10 0a1 1 0 1 1-2 0 1 1 0 0 1 2 0" },
    { href: "/records", label: "History", chord: "g r", icon: "M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l4 2" },
  ];
  const secondary = [
    { href: "/trends", label: "Trends", chord: "g t" },
    { href: "/costs", label: "Costs", chord: "g c" },
    { href: "/mqtt", label: "System health", chord: "g m" },
    { href: "/settings", label: "Settings", chord: "g s" },
  ];
  let menu: HTMLDialogElement;
  let current = $derived(page.url.pathname);
  $effect(() => {
    // Also close the sheet on navigation via keyboard shortcuts or browser history.
    if (current && menu.open) menu.close();
  });
</script>

{#snippet links(items: typeof secondary, desktop = false)}
  {#each items as item (item.href)}
    <a href={item.href} aria-current={current === item.href ? "page" : undefined}
      onclick={() => menu.close()}
      class="flex min-h-11 items-center justify-between rounded-md px-3 text-sm text-text-muted hover:bg-bg-elev aria-[current=page]:bg-bg-elev aria-[current=page]:font-semibold aria-[current=page]:text-text">
      {desktop && item.href === "/" ? "Dashboard" : item.label}
      {#if desktop}<kbd class="text-xs text-text-subtle">{item.chord}</kbd>{/if}
    </a>
  {/each}
{/snippet}

{#snippet account()}
  <div class="flex items-center justify-between gap-2 border-t border-border px-3 py-2 text-sm text-text-muted">
    <span class="truncate">{$auth.user ?? "—"}</span>
    <button class="min-h-11 shrink-0 rounded-sm px-2 hover:bg-bg-elev" onclick={() => auth.logout()}>Log out</button>
  </div>
{/snippet}

<aside class="sticky top-0 hidden h-dvh w-[220px] shrink-0 flex-col overflow-y-auto border-r border-border bg-bg-panel md:flex">
  <div class="px-5 py-6 text-lg font-semibold tracking-tight">KeroTrack</div>
  <nav aria-label="Main" class="flex-1 px-2">
    {@render links(primary, true)}
    <hr class="my-3 border-border" />
    {@render links(secondary, true)}
  </nav>
  {@render account()}
</aside>

<nav aria-label="Mobile" class="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-border bg-bg-panel pb-[env(safe-area-inset-bottom)] text-xs font-medium text-text-muted md:hidden">
  {#each primary as item (item.href)}
    <a href={item.href} aria-current={current === item.href ? "page" : undefined}
      class="flex flex-col items-center gap-1 py-2 aria-[current=page]:bg-bg-elev aria-[current=page]:text-text">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d={item.icon} /></svg>
      {item.label}
    </a>
  {/each}
  <button class="flex flex-col items-center gap-1 py-2" class:bg-bg-elev={secondary.some(item => item.href === current)}
    aria-haspopup="dialog" aria-controls="more-nav" onclick={() => menu.showModal()}>
    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      {#each [5,12,19] as cx}<circle {cx} cy="12" r="2" />{/each}
    </svg>
    More
  </button>
</nav>

<dialog bind:this={menu} id="more-nav" aria-label="More pages" class="mx-auto mb-0 mt-auto w-full max-w-md rounded-t-xl border border-border bg-bg-panel p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] text-text backdrop:bg-black/50">
  <div class="flex items-center justify-between px-3">
    <strong>KeroTrack</strong>
    <button class="min-h-11 text-sm" onclick={() => menu.close()}>Close</button>
  </div>
  <nav aria-label="Additional pages">{@render links(secondary)}</nav>
  {@render account()}
</dialog>
