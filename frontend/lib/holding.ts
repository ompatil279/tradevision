import type { Candle } from "./explore";

export function outcomes(rows: Candle[], horizon: number, overlap: boolean) {
  if (!Number.isSafeInteger(horizon) || horizon < 1)
    throw RangeError("Choose a positive whole number of bars");
  const windows = [];
  for (let i = horizon; i < rows.length; i += overlap ? 1 : horizon) {
    const a = rows[i - horizon],
      b = rows[i];
    windows.push({
      from: a.day,
      to: b.day,
      entry: a.close,
      exit: b.close,
      change: 100 * (b.close / a.close - 1),
    });
  }
  return windows;
}

export function distribution(windows: ReturnType<typeof outcomes>) {
  if (!windows.length) return null;
  const sorted = [...windows].sort((a, b) => a.change - b.change);
  const n = sorted.length,
    mid = Math.floor(n / 2);
  const median =
    (sorted[mid].change + sorted[Math.floor((n - 1) / 2)].change) / 2;
  return {
    median,
    positive: (100 * sorted.filter((v) => v.change > 0).length) / n,
    best: sorted[n - 1],
    worst: sorted[0],
  };
}
