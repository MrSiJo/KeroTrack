<script lang="ts">
  import { onMount } from "svelte";
  import SettingsForm from "$lib/components/SettingsForm.svelte";
  import SettingsNav from "$lib/components/SettingsNav.svelte";
  import { ApiError } from "$lib/api";
  import { formatSaveErrors, settings } from "$lib/stores/settings";

  let pending = $state<Record<string, unknown>>({});
  let saving = $state(false);
  let saveError = $state<string | null>(null);
  let saveOk = $state(false);
  let fieldErrors = $state<Record<string, string>>({});

  onMount(() => {
    void settings.refresh();
  });

  function setPending(key: string, value: unknown) {
    pending = { ...pending, [key]: value };
    saveOk = false;
    if (fieldErrors[key]) {
      const { [key]: _gone, ...rest } = fieldErrors;
      fieldErrors = rest;
    }
  }

  function forgetReset(keys: string[]) {
    for (const key of keys) {
      delete pending[key];
      delete fieldErrors[key];
    }
    saveOk = false;
    saveError = null;
  }

  async function save() {
    if (!Object.keys(pending).length) return;
    saving = true;
    saveError = null;
    saveOk = false;
    try {
      const result = await settings.save(pending);
      // Saved keys are no longer pending; failed keys stay for another go.
      const failed = new Set(result.errors.map((e) => e.key));
      pending = Object.fromEntries(
        Object.entries(pending).filter(([k]) => failed.has(k)),
      );
      fieldErrors = Object.fromEntries(
        result.errors.map((e) => [e.key, e.message]),
      );
      if (result.ok) {
        saveOk = true;
      } else {
        saveError = formatSaveErrors(result.errors);
      }
    } catch (err) {
      saveError = err instanceof ApiError ? err.message : (err as Error).message;
    } finally {
      saving = false;
    }
  }
</script>

<div class="space-y-4">
  <header class="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-2 border-b border-border bg-bg-page py-2">
    <h1 class="text-lg font-semibold">Settings</h1>
    <div class="flex min-w-0 flex-wrap items-center gap-3">
      {#if saveError}<span role="alert" class="max-w-prose wrap-break-word text-sm text-brand-red">{saveError}</span>{/if}
      {#if saveOk}<span role="status" class="text-sm text-brand-emerald">Saved</span>{/if}
      <button
        class="rounded-sm bg-blue-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        onclick={save}
        disabled={saving || !Object.keys(pending).length}
      >
        {saving ? "Saving…" : `Save${Object.keys(pending).length ? ` (${Object.keys(pending).length})` : ""}`}
      </button>
    </div>
  </header>

  {#if $settings.error}
    <p class="text-xs text-brand-red">{$settings.error}</p>
  {/if}

  <div class="grid min-w-0 items-start gap-4 lg:grid-cols-[14rem_minmax(0,1fr)]">
    <SettingsNav />
    <SettingsForm {pending} {fieldErrors} onReset={forgetReset} onChange={setPending} />
  </div>
</div>
