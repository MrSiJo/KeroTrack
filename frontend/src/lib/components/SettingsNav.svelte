<script lang="ts">
  import { settings } from "$lib/stores/settings";
  import { activeGroup, categories, groupLabel, search } from "$lib/stores/settingsUi";

  let sections = $derived(categories(Object.keys($settings.groups)));

  function setActive(group: string) {
    activeGroup.set(group);
    search.set("");
  }

  $effect(() => {
    if ($settings.items.length && !sections.some(section => section.groups.includes($activeGroup))) {
      setActive(sections[0].groups[0]);
    }
  });
</script>

<aside class="min-w-0 space-y-3 rounded-xl border border-border bg-bg-panel p-3 text-sm">
  <label for="settings-query" class="block font-medium">Search all settings</label>
  <div class="flex items-center gap-2">
    <input id="settings-query" type="search" placeholder="Name or keyword"
      class="w-full min-w-0 rounded-sm border border-border bg-bg-elev px-3 py-2 text-sm"
      bind:value={$search} />
    {#if $search}
      <button class="py-2 underline" onclick={() => search.set("")}>Clear</button>
    {/if}
  </div>
  <select aria-label="Settings category" class="w-full rounded-sm border border-border bg-bg-elev text-sm lg:hidden"
    value={$search.trim() ? "" : $activeGroup} onchange={(event) => setActive(event.currentTarget.value)}>
    {#if $search.trim()}<option disabled value="">Search results</option>{/if}
    {#each sections as section}
      <optgroup label={section.label}>
        {#each section.groups as group}
          <option value={group}>{groupLabel(group)}</option>
        {/each}
      </optgroup>
    {/each}
  </select>
  <nav class="hidden space-y-3 lg:block" aria-label="Settings categories">
    {#each sections as section}
      <div class="border-t border-border pt-3">
        <h2 class="mb-1 px-2 font-semibold">{section.label}</h2>
        {#each section.groups as group}
          <button class="block w-full rounded-sm px-2 py-2 text-left text-text-muted hover:bg-bg-elev aria-pressed:bg-bg-elev aria-pressed:text-text"
            aria-pressed={!$search.trim() && $activeGroup === group} onclick={() => setActive(group)}>
            {groupLabel(group)}
          </button>
        {/each}
      </div>
    {/each}
  </nav>
</aside>
