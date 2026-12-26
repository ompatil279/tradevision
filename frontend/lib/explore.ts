export type Candle = { day: string; open: number; high: number; low: number; close: number };

export function calendarDay(timestamp: string, zone: string) {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit",
  }).format(new Date(timestamp));
}

export function annualCoverage(rows: Candle[], through: string) {
  if (!rows.length) return [];
  const counts = new Map<string, number>();
  for (const row of rows) {
    const year = row.day.slice(0, 4);
    counts.set(year, (counts.get(year) ?? 0) + 1);
  }
  const first = Number(rows[0].day.slice(0, 4));
  const last = Math.max(Number(through.slice(0, 4)), Number(rows[rows.length - 1].day.slice(0, 4)));
  return Array.from({ length: last - first + 1 }, (_, i) => {
    const year = String(first + i);
    return { year, count: counts.get(year) ?? 0 };
  });
}

export function describe(rows: Candle[]) {
  if (!rows.length) return null;
  const first = rows[0], last = rows[rows.length - 1];
  let high = first.high, low = first.low, peak = first.close, drawdown = 0;
  for (const bar of rows) {
    high = Math.max(high, bar.high);
    low = Math.min(low, bar.low);
    peak = Math.max(peak, bar.close);
    drawdown = Math.min(drawdown, (bar.close / peak - 1) * 100);
  }
  return { first, last, high, low, drawdown,
    change: rows.length > 1 ? (last.close / first.close - 1) * 100 : null };
}

export function monthlyReturns(rows: Candle[]) {
  const closes = new Map<string, Candle>();
  for (const row of rows) closes.set(row.day.slice(0, 7), row);
  const months = new Map<string, { from: string; to: string; change: number }>();
  for (const [month, end] of closes) {
    const date = new Date(month + "-01T00:00:00Z");
    date.setUTCMonth(date.getUTCMonth() - 1);
    const start = closes.get(date.toISOString().slice(0, 7));
    if (start) months.set(month, {
      from: start.day, to: end.day, change: 100 * (end.close / start.close - 1),
    });
  }
  return months;
}
