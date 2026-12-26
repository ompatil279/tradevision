import { useId, useMemo, useState } from "react";
import { candleContext, type Candle } from "@/lib/explore";

const fmt = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 4 });

export function Trace({ rows }: { rows: Candle[] }) {
  const id = useId();
  const [cursor, setCursor] = useState<number | null>(null);
  const [view, setView] = useState("Close");
  const last = rows.length - 1;
  const index = Math.min(cursor ?? last, last);
  const bar = rows[index];
  const context = candleContext(rows, index);
  const loss = view === "Drawdown";
  const { values, max, min, x, y, line } = useMemo(() => geometry(rows, loss), [rows, loss]);
  const tick = (v: number) => loss ? v.toFixed(2) + "%" : fmt.format(v);
  return <div className="trace">
    <div className="years">
      {["Close", "Drawdown"].map(v => <button key={v} aria-pressed={view === v} onClick={() => setView(v)}>{v}</button>)}
      <strong className="end">{bar.day} · {tick(values[index])}</strong>
    </div>
    <div className="session-plot" style={{color: loss ? "var(--loss)" : "var(--ice)"}}>
      <svg viewBox="0 0 1000 256" preserveAspectRatio="none" role="img"
        aria-label={view + " from " + rows[0].day + " through " + rows[last].day}
        onPointerMove={e => {
          const rect = e.currentTarget.getBoundingClientRect();
          setCursor(Math.max(0, Math.min(last, Math.round((e.clientX - rect.left) / rect.width * last))));
        }}
        onPointerDown={e => {
          const rect = e.currentTarget.getBoundingClientRect();
          setCursor(Math.max(0, Math.min(last, Math.round((e.clientX - rect.left) / rect.width * last))));
        }}>
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="currentColor" stopOpacity=".32" />
            <stop offset="1" stopColor="currentColor" stopOpacity=".01" />
          </linearGradient>
        </defs>
        {[16,72,128,184,240].map(v => <path key={v} d={"M0 " + v + "h1000"} stroke="var(--edge)" strokeDasharray="4 6" />)}
        {last > 0 && <>
          <polygon points={line + " 1000,256 0,256"} fill={"url(#" + id + ")"} />
          <polyline points={line} stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" fill="none" />
        </>}
        <path d={"M" + x(index) + " 0v256"} stroke="currentColor" strokeDasharray="4 4" />
      </svg>
      <i style={{left: x(index) / 10 + "%", top: y(values[index]) / 2.56 + "%"}} />
      <div className="axis"><span>{tick(max)}</span><span>{tick(min)}</span></div>
    </div>
    <input type="range" aria-label="Inspect session" min={0} max={last} value={index}
      disabled={!last} aria-valuetext={bar.day + " " + view + " " + tick(values[index])}
      onChange={e => setCursor(Number(e.target.value))} />
    <div className="inspection">
      <span>Open <b>{fmt.format(bar.open)}</b></span>
      <span>High <b>{fmt.format(bar.high)}</b></span>
      <span>Low <b>{fmt.format(bar.low)}</b></span>
      <span>Close <b>{fmt.format(bar.close)}</b></span>
      <button onClick={() => setCursor(null)}>Latest</button>
    </div>
    <small>Move over the chart or use the slider and arrow keys. Sessions are equally spaced.
      {loss && " Drawdown is measured from the highest close so far in this period."}</small>
    <div className="candle-inspect">
      <div className="eyebrow">SESSION STUDY / {bar.day}</div>
      <div className="years">
        {context.flags.length ? context.flags.map(flag => <span className="flag" key={flag}>{flag}</span>)
          : <span>No matching pattern</span>}
      </div>
      <div className="candle-strip">
        {rows.slice(Math.max(0, index - 19), index + 1).map((candle, i, subset) => {
          const high = Math.max(...subset.map(row => row.high));
          const low = Math.min(...subset.map(row => row.low));
          const y = (n: number) => high === low ? 50 : 6 + (high - n) / (high - low) * 88;
          return <button key={candle.day} aria-label={"Inspect " + candle.day}
            aria-pressed={candle === bar} onClick={() => setCursor(index - subset.length + i + 1)}
            title={candle.day + " · " + fmt.format(candle.close)}>
            <svg viewBox="0 0 20 100" preserveAspectRatio="none" aria-hidden="true"
              className={candle.close >= candle.open ? "up" : "down"}>
              <path d={"M10 " + y(candle.high) + "V" + y(candle.low)} stroke="currentColor" vectorEffect="non-scaling-stroke" />
              <rect x="4" y={y(Math.max(candle.open,candle.close))} width="12"
                height={Math.max(1,Math.abs(y(candle.open)-y(candle.close)))} fill="currentColor" />
            </svg>
          </button>;
        })}
      </div>
      <div className="inspection">
        {context.support == null || context.resistance == null
          ? <span>Levels need 20 earlier bars in this period.</span>
          : <><span>Prior support <b>{fmt.format(context.support)}</b></span>
            <span>Prior resistance <b>{fmt.format(context.resistance)}</b></span></>}
      </div>
      <details>
        <summary>How these patterns are identified</summary>
        <p>Up to 20 candles end at the selected session. Support and resistance use the lowest low and highest high of the preceding 20 bars. A close outside these bounds marks a breakdown or breakout.</p>
        <p>A doji has a body up to 10% of a nonzero range. An inside bar stays strictly within the previous range. A gap separates two ranges. Engulfing means an opposite candle body fully covers the previous body. These rules describe prices and make no forecast.</p>
      </details>
    </div>
  </div>;
}

function geometry(rows: Candle[], loss: boolean) {
  const last = rows.length - 1;
  let peak = rows[0].close;
  const values = rows.map(row => {
    peak = Math.max(row.close, peak);
    return loss ? (row.close / peak - 1) * 100 : row.close;
  });
  const max = Math.max(...values), min = Math.min(...values);
  const x = (i: number) => last ? i / last * 1000 : 500;
  const y = (v: number) => max === min ? 128 : 16 + (max - v) / (max - min) * 224;
  const line = values.map((v,i) => x(i).toFixed(2) + "," + y(v).toFixed(2)).join(" ");
  return { values, max, min, x, y, line };
}
