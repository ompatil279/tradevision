export function breadth<T extends { change: number }>(quotes: T[]) {
  const advances = quotes
    .filter((q) => q.change > 0)
    .sort((a, b) => b.change - a.change);
  const declines = quotes
    .filter((q) => q.change < 0)
    .sort((a, b) => a.change - b.change);
  const flat = quotes.filter((q) => q.change === 0);
  return {
    advances,
    declines,
    flat,
    total: advances.length + declines.length + flat.length,
  };
}

export function trailingChange(rows: { close: number }[], intervals: number) {
  if (!Number.isInteger(intervals) || intervals < 1 || rows.length <= intervals)
    return NaN;
  const a = rows[rows.length - 1 - intervals].close,
    b = rows[rows.length - 1].close;
  return a > 0 && b > 0 && Number.isFinite(a + b) ? (b / a - 1) * 100 : NaN;
}
