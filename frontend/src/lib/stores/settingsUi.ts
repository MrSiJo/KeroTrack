import { writable } from "svelte/store";

const KEY = "kerotrack.settings.activeGroup";

function loadInitial(): string {
  if (typeof window === "undefined") return "tank";
  try {
    return window.localStorage.getItem(KEY) ?? "tank";
  } catch {
    return "tank";
  }
}

export const activeGroup = writable(loadInitial());
export const search = writable("");

activeGroup.subscribe((value) => {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(KEY, value);
  } catch {
    // A blocked storage area should only disable persistence.
  }
});

export function categories(groups: string[]) {
  const everyday = ["tank", "buying", "prices", "alerts", "notifications", "currency", "web"];
  return [
    { label: "Everyday", groups: [...everyday.filter(g => groups.includes(g)), "account"] },
    { label: "Advanced", groups: [...groups.filter(g => !everyday.includes(g)), "maintenance"] },
  ];
}

export function groupLabel(group: string) {
  const names: Record<string, string> = {
    mqtt: "MQTT connection", web: "Appearance", projection: "Forecast model",
    schedule: "Scheduled jobs", detection: "Sensor detection",
  };
  return names[group] ?? group.charAt(0).toUpperCase() + group.slice(1).replaceAll("_", " ");
}
