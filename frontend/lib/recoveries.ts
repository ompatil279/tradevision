import type { Candle } from "./explore";

export type Decline = {
  peak: string;
  trough: string;
  recovered: string | null;
  depth: number;
  bars: number;
};

// Use the last equal high before a dip. An exact retest ends that episode.
export function declines(rows: Candle[]) {
  const episodes: Decline[] = [];
  let peak = 0,
    trough = 0;
  function add(end: number, recovered: string | null) {
    episodes.push({
      peak: rows[peak].day,
      trough: rows[trough].day,
      recovered,
      depth: (rows[trough].close / rows[peak].close - 1) * 100,
      bars: end - peak,
    });
  }
  for (let i = 1; i < rows.length; i++) {
    if (rows[i].close >= rows[peak].close) {
      if (trough !== peak) add(i, rows[i].day);
      peak = trough = i;
    } else if (rows[i].close < rows[trough].close) {
      trough = i;
    }
  }
  if (trough !== peak) add(rows.length - 1, null);
  return episodes;
}
