<script lang="ts">
  import { onMount, tick } from "svelte";
  import { goto } from "$app/navigation";

  import { api, ApiError } from "$lib/api";
  import { formatSaveErrors, settings } from "$lib/stores/settings";
  import { get } from "svelte/store";

  let step = $state(1);
  let saving = $state(false);
  let loaded = $state(false);
  let error = $state<string | null>(null);
  let heading: HTMLHeadingElement;
  let alert = $state<HTMLParagraphElement>();
  const stages = ["Sensor", "Tank", "Boiler"];

  // Pre-filled from the live settings snapshot in onMount so the wizard
  // never drifts from the catalogue defaults in backend/.../schema.py.
  // Initial values are placeholders only and never reach the API — Save
  // is gated on `loaded`.
  let mqttBroker = $state("");
  let mqttPort = $state(1883);
  let mqttUsername = $state("");
  let mqttPassword = $state("");
  let mqttTopicReadings = $state("");
  let mqttTopicReadingsPublish = $state("");
  let mqttTopicAnalytics = $state("");
  let mqttTopicCostanalysis = $state("");

  let tankCapacity = $state(0);
  let tankLength = $state(0);
  let tankWidth = $state(0);
  let tankHeight = $state(0);

  let boilerModel = $state("");
  let boilerBurner = $state("");
  let boilerNozzle = $state(0);
  let boilerInputKw = $state(0);
  let boilerOutputKw = $state(0);
  let boilerEfficiency = $state(0);

  // Snapshot of values at load time, used to send only changed keys.
  let initial: Record<string, unknown> = {};

  onMount(() => { void loadSettings(); });

  async function loadSettings() {
    error = null;
    await settings.refresh();
    const snapshot = get(settings);
    if (snapshot.error) {
      error = "Could not load your settings. Check the connection and try again.";
      return;
    }
    const lookup = (k: string) =>
      snapshot.items.find((i) => i.key === k)?.value;
    const str = (k: string, fallback = "") => {
      const v = lookup(k);
      return v == null ? fallback : String(v);
    };
    const num = (k: string, fallback = 0) => {
      const v = lookup(k);
      return typeof v === "number" ? v : fallback;
    };

    mqttBroker = str("mqtt.broker", "localhost");
    mqttPort = num("mqtt.port", 1883);
    mqttUsername = str("mqtt.username");
    mqttTopicReadings = str("mqtt.topic_readings");
    mqttTopicReadingsPublish = str("mqtt.topic_readings_publish");
    mqttTopicAnalytics = str("mqtt.topic_analytics");
    mqttTopicCostanalysis = str("mqtt.topic_costanalysis");

    tankCapacity = num("tank.capacity_l");
    tankLength = num("tank.length_cm");
    tankWidth = num("tank.width_cm");
    tankHeight = num("tank.height_cm");

    boilerModel = str("boiler.model");
    boilerBurner = str("boiler.burner");
    boilerNozzle = num("boiler.nozzle");
    boilerInputKw = num("boiler.input_kw");
    boilerOutputKw = num("boiler.output_kw");
    boilerEfficiency = num("boiler.efficiency_pct");

    initial = {
      "mqtt.broker": mqttBroker,
      "mqtt.port": mqttPort,
      "mqtt.username": mqttUsername,
      "mqtt.topic_readings": mqttTopicReadings,
      "mqtt.topic_readings_publish": mqttTopicReadingsPublish,
      "mqtt.topic_analytics": mqttTopicAnalytics,
      "mqtt.topic_costanalysis": mqttTopicCostanalysis,
      "tank.capacity_l": tankCapacity,
      "tank.length_cm": tankLength,
      "tank.width_cm": tankWidth,
      "tank.height_cm": tankHeight,
      "boiler.model": boilerModel,
      "boiler.burner": boilerBurner,
      "boiler.nozzle": boilerNozzle,
      "boiler.input_kw": boilerInputKw,
      "boiler.output_kw": boilerOutputKw,
      "boiler.efficiency_pct": boilerEfficiency,
    };
    loaded = true;
  }

  async function moveTo(next: number) {
    step = next;
    await tick();
    heading.focus();
    heading.scrollIntoView({ block: "start" });
  }

  function dismiss() {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem("kerotrack.onboarding.dismissed", "1");
    }
    void goto("/");
  }

  async function finish() {
    if (!loaded || saving) return;
    saving = true;
    error = null;
    const current: Record<string, unknown> = {
      "mqtt.broker": mqttBroker,
      "mqtt.port": mqttPort,
      "mqtt.username": mqttUsername,
      "mqtt.topic_readings": mqttTopicReadings,
      "mqtt.topic_readings_publish": mqttTopicReadingsPublish,
      "mqtt.topic_analytics": mqttTopicAnalytics,
      "mqtt.topic_costanalysis": mqttTopicCostanalysis,
      "tank.capacity_l": tankCapacity,
      "tank.length_cm": tankLength,
      "tank.width_cm": tankWidth,
      "tank.height_cm": tankHeight,
      "boiler.model": boilerModel,
      "boiler.burner": boilerBurner,
      "boiler.nozzle": boilerNozzle,
      "boiler.input_kw": boilerInputKw,
      "boiler.output_kw": boilerOutputKw,
      "boiler.efficiency_pct": boilerEfficiency,
    };
    const diff: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(current)) {
      if (value !== initial[key]) diff[key] = value;
    }
    if (mqttPassword) diff["mqtt.password"] = mqttPassword;
    try {
      if (Object.keys(diff).length > 0) {
        const res = await api.bulkSetSettings(diff);
        if (res.errors && res.errors.length > 0) {
          // The endpoint answers 200 even when keys are rejected.
          for (const key of res.saved) {
            if (key === "mqtt.password") mqttPassword = "";
            else initial[key] = current[key];
          }
          const group = res.errors[0].key.split(".")[0];
          step = group === "mqtt" ? 1 : group === "tank" ? 2 : 3;
          const schema = get(settings).schema;
          error = formatSaveErrors(
            res.errors.map((e) => ({
              key: e.key,
              label: schema.find((d) => d.key === e.key)?.label ?? e.key,
              message: e.message,
            })),
          );
          return;
        }
      }
      if (typeof localStorage !== "undefined") {
        localStorage.setItem("kerotrack.onboarding.dismissed", "1");
      }
      void goto("/");
    } catch (err) {
      error = err instanceof ApiError ? err.message : (err as Error).message;
    } finally {
      saving = false;
      if (error) {
        await tick();
        alert?.focus();
      }
    }
  }
</script>

<div class="mx-auto min-w-0 max-w-2xl rounded-xl border border-border bg-bg-panel p-4 sm:p-6">
  <header class="flex flex-wrap items-center justify-between gap-x-4">
    <h1 bind:this={heading} tabindex="-1" class="scroll-mt-5 text-xl font-semibold text-text">
      Set up KeroTrack
      <span class="sr-only">Step {step} of 3, {stages[step - 1]}</span>
    </h1>
    <button
      type="button"
      class="text-sm text-text-muted underline underline-offset-4 hover:text-text"
      onclick={dismiss}
      disabled={saving}
    >
      Set up later
    </button>
  </header>

  <ol class="mt-4 grid grid-cols-3 gap-2 text-sm">
    {#each stages as stage, i}
      <li aria-current={step === i + 1 ? "step" : undefined}
        class={`border-t-4 pt-2 ${i < step ? "border-brand-blue" : "border-border"} ${i + 1 === step ? "font-semibold" : "text-text-muted"}`}>
        {i + 1}. {stage}
      </li>
    {/each}
  </ol>

  {#if error}
    <p role="alert" tabindex="-1" bind:this={alert} class="mt-4 text-sm text-brand-red wrap-anywhere">{error}</p>
  {/if}

  {#if !loaded}
    {#if error}
      <button class="mt-3 text-sm underline" onclick={loadSettings}>Retry</button>
    {:else}
      <p role="status" class="mt-4 text-sm text-text-muted">Loading settings…</p>
    {/if}
  {:else}
    <form onsubmit={(event) => {
      event.preventDefault();
      if (step < 3) void moveTo(step + 1);
      else void finish();
    }}>
      <fieldset disabled={saving} class="min-w-0">
        {#if step === 1}
          <section class="mt-6 space-y-3">
            <h2 class="text-base font-semibold">Connect your sensor</h2>
            <p class="text-sm text-text-muted">Enter the MQTT broker your gateway uses to send tank readings. You can change these details later in Settings.</p>
            <label class="block min-w-0">
              <span class="text-sm text-text-muted">Host</span>
              <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" required bind:value={mqttBroker} placeholder="e.g. mqtt.lan" />
            </label>
            <div class="grid grid-cols-2 gap-3">
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Port</span>
                <input type="number" required class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" min="1" max="65535" bind:value={mqttPort} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Username</span>
                <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={mqttUsername} />
              </label>
            </div>
            <label class="block min-w-0">
              <span class="text-sm text-text-muted">Broker password</span>
              <input type="password" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={mqttPassword} autocomplete="new-password" />
              <span class="mt-1 block text-xs text-text-muted">Leave blank to keep the current password or if none is needed.</span>
            </label>
            <label class="block min-w-0">
              <span class="text-sm text-text-muted">Incoming readings topic</span>
              <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm font-mono text-text" required bind:value={mqttTopicReadings} placeholder="lilygo/+/RTL_433toMQTT/Oil-SonicAdv/+" />
              <span class="mt-1 block text-xs text-text-muted">The default works with LilyGO and OpenMQTTGateway. Each <code>+</code> matches one part of the topic, such as the sensor ID.</span>
            </label>

            <details class="rounded-sm border border-border bg-bg-elev/50 px-3 py-2">
              <summary class="cursor-pointer text-sm text-text-muted hover:text-text">Advanced output topics</summary>
              <div class="mt-3 space-y-3">
                <p class="text-xs text-text-subtle">KeroTrack sends readings, forecasts and costs to these topics. Keep the defaults for KeroDisplay and Home Assistant.</p>
                <label class="block min-w-0">
                  <span class="text-sm text-text-muted">Level topic (publish)</span>
                  <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm font-mono text-text" bind:value={mqttTopicReadingsPublish} />
                </label>
                <label class="block min-w-0">
                  <span class="text-sm text-text-muted">Analysis topic (publish)</span>
                  <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm font-mono text-text" bind:value={mqttTopicAnalytics} />
                </label>
                <label class="block min-w-0">
                  <span class="text-sm text-text-muted">Cost analysis topic (publish)</span>
                  <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm font-mono text-text" bind:value={mqttTopicCostanalysis} />
                </label>
              </div>
            </details>
          </section>
        {:else if step === 2}
          <section class="mt-6 space-y-3">
            <h2 class="text-base font-semibold text-text">Tank dimensions</h2>
            <p class="text-sm text-text-subtle">Check the capacity and dimensions against your tank specifications. KeroTrack uses them to display the oil level.</p>
            <div class="grid grid-cols-2 gap-3">
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Capacity (L)</span>
                <input type="number" required class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" step="any" bind:value={tankCapacity} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Length (cm)</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={tankLength} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Width (cm)</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={tankWidth} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Height (cm)</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={tankHeight} />
              </label>
            </div>
          </section>
        {:else}
          <section class="mt-6 space-y-3">
            <h2 class="text-base font-semibold text-text">Boiler (optional)</h2>
            <p class="text-sm text-text-subtle">These details help estimate costs and consumption. Keep the existing values for anything you’re unsure of.</p>
            <div class="grid grid-cols-2 gap-3">
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Model</span>
                <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={boilerModel} placeholder="e.g. Worcester Greenstar" />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Burner</span>
                <input class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={boilerBurner} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Nozzle (gph)</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={boilerNozzle} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Efficiency %</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={boilerEfficiency} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Input (kW)</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={boilerInputKw} />
              </label>
              <label class="block min-w-0">
                <span class="text-sm text-text-muted">Output (kW)</span>
                <input type="number" required step="any" class="mt-1 min-w-0 w-full rounded-sm border border-border-strong bg-bg-elev px-2 py-2 text-base sm:text-sm text-text" bind:value={boilerOutputKw} />
              </label>
            </div>
          </section>
        {/if}

        <p class="mt-5 text-sm text-text-muted">Save all three steps at the end. Choosing “Set up later” discards unsaved changes.</p>
        <footer class="mt-4 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            class="rounded-sm border border-border px-3 py-1.5 text-xs text-text-muted hover:border-border-strong hover:text-text disabled:opacity-50"
            onclick={() => moveTo(step - 1)}
            disabled={step === 1}
          >
            ← Back
          </button>
            <button
              type="submit"
              class="rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-50"
            >
              {step < 3 ? `Next · ${stages[step]}` : saving ? "Saving…" : "Save and finish"}
            </button>
        </footer>
      </fieldset>
    </form>
  {/if}
</div>
