type Entry = {
  title: string; source: string; at: string; severity: number; disputed: boolean;
  countries: string[]; companies: string[]; stocks: string[]; sectors: string[];
  commodities: string[]; channel: string; phase: string;
};

export function eventReview<T extends Entry>(
  events: T[], query: string, floor: number, contested: boolean, order: string,
) {
  const words = query.trim().toLowerCase().split(/\s+/);
  const matches = events.filter(e => {
    if (e.severity < floor || (contested && !e.disputed)) return false;
    const fields = [
      e.title, e.source, e.channel, e.phase, ...e.countries, ...e.companies,
      ...e.stocks, ...e.sectors, ...e.commodities,
    ].join(" ").toLowerCase();
    return words.every(word => fields.includes(word));
  });
  return matches.sort((a,b) => {
    const delta = Date.parse(b.at) - Date.parse(a.at);
    return order === "Severity" ? b.severity - a.severity || delta : delta;
  });
}

export type ExposureKind = "sectors" | "stocks" | "commodities";

export function exposureCounts(events: Entry[], kind: ExposureKind) {
  const counts = new Map<string, number>();
  for (const event of events) {
    for (const label of new Set(event[kind])) {
      if (label.trim()) counts.set(label, (counts.get(label) ?? 0) + 1);
    }
  }
  return [...counts].sort(([a, x], [b, y]) => y - x || a.localeCompare(b));
}
