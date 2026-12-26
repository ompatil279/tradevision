import { useId, useMemo, useState } from "react";
import type { Candle } from "@/lib/explore";

const fmt = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 4 });

export function Trace({ rows }: { rows: Candle[] }) {
  const id = useId();
  const [cursor, setCursor] = useState<number | null>(null);
  const [view, setView] = useState("Close");
  const last = rows.length - 1;
  const index = Math.min(cursor ?? last, last);
  const bar = rows[index];
  const loss = view === "Drawdown";
  const { values, max, min, x, y, line } = useMemo(() => geometry(rows, loss), [rows, loss]);
  const tick = (v: number) => loss ? v.toFixed(2) + "%" : fmt.format(v);
  return <div className="trace">
    <div className="years">
      {["Close", "Drawdown"].map(v => <button key={v} aria-pressed={view === v} onClick={() => setView(v)}>{v}</button>)}
      <strong className="end">{bar.day} · {tick(values[index])}</strong>
    </div>
    <div className="plot" style={{color: loss ? "#ff8b98" : "#68e4cd"}}>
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
        {[16,72,128,184,240].map(v => <path key={v} d={"M0 " + v + "h1000"} stroke="#30435d" strokeDasharray="4 6" />)}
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
