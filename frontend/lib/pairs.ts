type Quote = { day: string; close: number };
// Both inputs come from the sorted, date-unique daily reader.
export function align(asset: Quote[], benchmark: Quote[]) {
  const byDay = new Map(benchmark.map((q) => [q.day, q.close]));
  return asset.flatMap(({ day, close }) => {
    const b = byDay.get(day);
    return b === undefined ? [] : [{ day, a: close, b }];
  });
}

type Pair = ReturnType<typeof align>[number];

function moments(
  changes: { x: number; y: number }[],
  end: number,
  size: number,
) {
  let x = 0,
    y = 0,
    xx = 0,
    yy = 0,
    xy = 0;
  for (let i = end - size, n = 1; i < end; i++, n++) {
    const p = changes[i],
      dx = p.x - x,
      dy = p.y - y;
    x += dx / n;
    y += dy / n;
    xx += dx * (p.x - x);
    yy += dy * (p.y - y);
    xy += dx * (p.y - y);
  }
  const defined = yy > 1e-24 * size;
  return {
    beta: defined ? xy / yy : null,
    correlation:
      defined && xx > 1e-24 * size
        ? Math.max(-1, Math.min(1, xy / Math.sqrt(xx * yy)))
        : null,
  };
}

export function compare(rows: Pair[], window: number) {
  if (![5, 20, 60].includes(window))
    throw RangeError("Choose 5, 20 or 60 intervals");
  const changes = rows
    .slice(1)
    .map(({ a, b }, i) => ({ x: a / rows[i].a - 1, y: b / rows[i].b - 1 }));
  const points = rows.map(({ day, a, b }, i) => ({
    day,
    asset: (a / rows[0].a) * 100,
    benchmark: (b / rows[0].b) * 100,
    rolling: i < window ? null : moments(changes, i, window).correlation,
  }));
  const full =
    changes.length < 3
      ? { beta: null, correlation: null }
      : moments(changes, changes.length, changes.length);
  const wins = changes.filter(({ x, y }) => x > y + 1e-12).length;
  return { points, ...full, wins };
}
