<script lang="ts">
  import { onMount } from "svelte";
  import HeroShell from "$lib/components/HeroShell.svelte";
  import { readingAge } from "$lib/readingAge";
  import { bucketMessagesPerMinute, recentActivity } from "$lib/heroes/mqttPulse";

  let { items }: { items: { topic: string; ts: number }[] } = $props();
  let now = $state(Date.now());
  let activity = $derived(recentActivity(items, now));
  let buckets = $derived(bucketMessagesPerMinute(activity.times, now));
  let maxBucket = $derived(Math.max(1, ...buckets));

  onMount(() => {
    const timer = setInterval(() => now = Date.now(), 15000);
    return () => clearInterval(timer);
  });
</script>

<HeroShell size="full" accent="emerald" label="Message activity" range="Last hour"
  headline={activity.latest == null ? "No messages yet" : `Last message · ${readingAge((now - activity.latest) / 1000)}`}
  sub={`${activity.times.length} message${activity.times.length === 1 ? "" : "s"} across ${activity.topics} topic${activity.topics === 1 ? "" : "s"} in the recent feed`}>
  <div class="flex h-16 w-full items-end gap-px" aria-hidden="true">
    {#each buckets as count}
      <div class="flex-1 bg-brand-blue" style:height={`${Math.max(2, count / maxBucket * 100)}%`}
        style:opacity={count ? 1 : 0.15}></div>
    {/each}
  </div>
</HeroShell>
