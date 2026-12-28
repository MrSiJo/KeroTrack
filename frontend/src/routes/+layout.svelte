<script lang="ts">
  import { onMount } from "svelte";
  import { goto } from "$app/navigation";
  import { page } from "$app/state";

  import "@fontsource-variable/inter/index.css";
  import "../app.css";
  import { readingAge } from "$lib/readingAge";

  import KeyboardHints from "$lib/components/KeyboardHints.svelte";
  import Sidebar from "$lib/components/Sidebar.svelte";
  import ThemeToggle from "$lib/components/ThemeToggle.svelte";
  import { registerKeroTrackTheme } from "$lib/charts/theme";
  import { get } from "svelte/store";

  import { auth } from "$lib/stores/auth";
  import { liveStatus } from "$lib/stores/liveStatus";
  import { settings } from "$lib/stores/settings";

  let { children } = $props();

  onMount(() => {
    registerKeroTrackTheme();
    void auth.refresh();
  });

  $effect(() => {
    const path = page.url.pathname;
    if ($auth.loading) return;
    if ($auth.needsSetup) {
      if (path !== "/setup") goto("/setup");
      return;
    }
    if (!$auth.user) {
      if (path !== "/login" && path !== "/setup") goto("/login");
      return;
    }
    // Authenticated — boot live status + SSE.
    void liveStatus.refresh();
    liveStatus.start();

    // Onboarding gate — redirect once if user hasn't configured the basics.
    if (path === "/onboarding") return;
    if (typeof localStorage !== "undefined" && localStorage.getItem("kerotrack.onboarding.dismissed") === "1") return;
    void settings.refresh().then(() => {
      const snapshot = get(settings);
      const items = snapshot.items;
      if (!items.length) return;
      const broker = items.find((i) => i.key === "mqtt.broker")?.value;
      const username = items.find((i) => i.key === "mqtt.username")?.value;
      const apprise = items.find((i) => i.key === "notifications.apprise_urls")?.value;
      const appriseEmpty = !Array.isArray(apprise) || apprise.length === 0;
      if (broker === "localhost" && (!username || username === "") && appriseEmpty) {
        void goto("/onboarding");
      }
    });
  });

  const titles: Record<string, string> = {
    "/": "Dashboard", "/mqtt": "System health", "/records": "History",
    "/buying": "Buying", "/forecast": "Forecast", "/settings": "Settings",
    "/trends": "Trends", "/costs": "Costs", "/onboarding": "Getting started",
  };
  let silence = $derived(Number($settings.items.find(i => i.key === "alerts.sensor_silence_minutes")?.value ?? 90));
  let age = $derived($liveStatus.health?.age_seconds);
  let stale = $derived(age != null && silence > 0 && age >= silence * 60);

  $effect(() => {
    if (!$auth.user) return;
    const timer = setInterval(() => void liveStatus.refresh(), 60000);
    return () => {
      clearInterval(timer);
      liveStatus.stop();
    };
  });
</script>

<svelte:head>
  <title>KeroTrack v2</title>
</svelte:head>

<KeyboardHints />

{#if $auth.loading || $auth.needsSetup === null}
  <div class="grid h-screen place-items-center text-text-muted">Loading…</div>
{:else if $auth.needsSetup || !$auth.user}
  <div class="grid min-h-screen place-items-center bg-bg-page">
    {@render children?.()}
  </div>
{:else}
  <div class="flex min-h-screen bg-bg-page">
    <Sidebar />
    <div class="min-w-0 flex-1">
      <header class="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3 md:px-6">
        <span class="text-sm font-semibold">{titles[page.url.pathname] ?? "KeroTrack"}</span>
        <div class="flex items-center gap-3">
          <a href="/mqtt" class="text-xs hover:underline sm:text-sm"
            class:text-brand-amber={stale || !!$liveStatus.error}
            class:text-text-muted={!stale && !$liveStatus.error}>
            {#if $liveStatus.error}Status unavailable
            {:else if !$liveStatus.health}Checking sensor…
            {:else if age == null}{$liveStatus.health.last_reading_at ? "Age unknown" : "No reading"}
            {:else}{stale ? "Delayed" : "Sensor"} · {readingAge(age)}{/if}
          </a>
          <ThemeToggle />
        </div>
      </header>
      <main class="mx-auto max-w-(--breakpoint-2xl) px-4 pt-4 pb-[calc(6rem+env(safe-area-inset-bottom))] md:p-6">
        {@render children?.()}
      </main>
    </div>
  </div>
{/if}
