<script lang="ts">
  import { pounds } from "../../routes/costs/periods";
  type Period = { start_date?: string; end_date?: string; total_cost?: number; daily_cost?: number };
  // The API returns completed refill periods, newest first. Their lengths vary.
  let { latest, previous }: { latest: Period; previous?: Period } = $props();
</script>

<section class="rounded-xl border border-border bg-bg-panel p-4">
  <h2 class="text-sm font-medium text-text-muted">Latest completed refill period</h2>
  <div class="mt-1 flex flex-wrap items-baseline gap-x-4 gap-y-1">
    <strong class="text-3xl">{pounds(latest.total_cost)}</strong>
    <span class="text-sm text-text-muted">{latest.start_date?.slice(0,10)} to {latest.end_date?.slice(0,10)}</span>
  </div>
  {#if latest.daily_cost != null}
    <p class="mt-2 text-sm">
      {pounds(latest.daily_cost)} per day
      {#if previous?.daily_cost != null}
        <span class="text-text-muted"> · {pounds(previous.daily_cost)} per day in the previous period</span>
      {/if}
    </p>
  {/if}
</section>
