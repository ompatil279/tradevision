type Report = {
  observed_at: string;
  sentiment: string;
  cluster: number;
  source: string;
  conflicts: number[];
};

export function recentReports<T extends Report>(
  rows: T[], asOf: string, hours: number, sentiment: string,
) {
  const until = Date.parse(asOf);
  return rows.filter(row => {
    const age = until - Date.parse(row.observed_at);
    return age >= 0 && age < hours * 3600000 &&
      (!sentiment || row.sentiment.toLowerCase().endsWith(sentiment.toLowerCase()));
  });
}

export function coverageSummary(rows: Report[]) {
  const events = new Set<number>();
  const flagged = new Set<number>();
  const publishers = new Set<string>();
  for (const row of rows) {
    events.add(row.cluster);
    publishers.add(row.source);
    if (row.conflicts.length) flagged.add(row.cluster);
  }
  return [
    ["Reports", rows.length],
    ["Distinct events", events.size],
    ["Publishers", publishers.size],
    ["Flagged events", flagged.size],
  ] as const;
}
