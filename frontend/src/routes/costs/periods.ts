export function pounds(amount: unknown): string {
  return typeof amount === "number" && Number.isFinite(amount)
    ? `£${amount.toFixed(2)}`
    : "—";
}

type Period = {
  end_date?: string;
  cost_per_hdd?: number | null;
  consumption_per_hdd?: number | null;
};

export function efficiencyRows(periods: Period[]) {
  return periods.map(p => ({
    date: p.end_date?.slice(0, 10) ?? "—",
    cost: Number.isFinite(p.cost_per_hdd) ? p.cost_per_hdd! : null,
    litres: Number.isFinite(p.consumption_per_hdd) ? p.consumption_per_hdd! : null,
  })).filter(p => p.cost !== null || p.litres !== null);
}
