"use client";
import { useEffect, useRef, useState } from "react";
import {
  CandlestickSeries,
  LineSeries,
  createChart,
  ColorType,
  type UTCTimestamp,
} from "lightweight-charts";
import type { Bar } from "@/app/data/page";
import { Select, Tabs } from "./common";

type Value = number | null;
export type Metrics = {
  values: Record<string, Value>;
  lines: Record<string, Value[]>;
  notes: Record<string, string>;
  patterns: string[];
  votes: Record<string, Value>;
  score: Value;
  volume_available: boolean;
  bars_used: number;
};
export type Comparison = Record<
  string,
  { score: Value; count: number; stale: boolean; gaps: number }
>;
type Point = { time: UTCTimestamp; value: number };
const format = (v: Value) =>
  v == null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: 4 });
const intraday = (frame: string) => !["1d", "1w", "1mo"].includes(frame);
export default function Studies({
  bars,
  metrics,
  comparison,
  frame,
}: {
  bars: Bar[];
  metrics: Metrics;
  comparison: Comparison;
  frame: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [indicator, select] = useState("SMA 20");
  const [drawing, tool] = useState("Pan");
  const [drawings, draw] = useState<Point[][]>([]);
  const [start, anchor] = useState<Point | null>(null);
  const [version, reset] = useState(0);
  const [levels, showLevels] = useState(true);
  const [cursor, setCursor] = useState<number | null>(null);
  const values = metrics.values;
  const family = indicator.split(" ")[0];
  const current = metrics.lines[indicator][cursor ?? bars.length - 1];
  const focus = bars[cursor ?? bars.length - 1] ?? bars[bars.length - 1];
  useEffect(() => {
    const chart = createChart(host.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#a2b3ce",
      },
      grid: {
        vertLines: { color: "#1f2a3b" },
        horzLines: { color: "#1f2a3b" },
      },
      timeScale: { timeVisible: intraday(frame), secondsVisible: false },
      rightPriceScale: { borderVisible: false },
    });
    const price = chart.addSeries(CandlestickSeries, {
      upColor: "#10b981",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#10b981",
      wickDownColor: "#ef4444",
    });
    const stamps = bars.map(
      (b) =>
        (Math.floor(Date.parse(b.observed_at) / 1000) + 19800) as UTCTimestamp,
    );
    price.setData(
      bars.map((b, i) => ({
        time: stamps[i],
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      })),
    );
    if (levels)
      for (const name of ["Support", "Resistance"]) {
        const value = values[name];
        if (value != null)
          price.createPriceLine({
            price: value,
            color: name === "Support" ? "#10b981" : "#ef646c",
            title: name,
            lineWidth: 1,
          });
      }
    const pane = [
      "RSI",
      "MACD",
      "ATR",
      "ADX",
      "StochRSI",
      "OBV",
      "CCI",
      "Momentum",
      "ROC",
      "Volume",
      "Volatility",
    ].includes(family)
      ? 1
      : 0;
    const line = chart.addSeries(
      LineSeries,
      { color: "#60a5fa", lineWidth: 2, priceLineVisible: false },
      pane,
    );
    line.setData(
      metrics.lines[indicator].map((value, i) =>
        value == null ? { time: stamps[i] } : { time: stamps[i], value },
      ),
    );
    if (pane) chart.panes()[1]?.setHeight(115);
    for (const points of drawings) {
      if (points.length === 1)
        price.createPriceLine({
          price: points[0].value,
          color: "#f59e0b",
          lineWidth: 2,
        });
      else
        chart
          .addSeries(LineSeries, {
            color: "#f59e0b",
            priceLineVisible: false,
            lastValueVisible: false,
          })
          .setData(points);
    }
    chart.subscribeCrosshairMove((e) => {
      const i = stamps.indexOf(e.time as UTCTimestamp);
      setCursor(i < 0 ? null : i);
    });
    chart.subscribeClick((e) => {
      if (!e.point || !e.time || drawing === "Pan" || e.paneIndex !== 0) return;
      const value = price.coordinateToPrice(e.point.y);
      if (value === null) return;
      const point = { time: e.time as UTCTimestamp, value: Number(value) };
      if (drawing === "Level") draw((list) => [...list, [point]]);
      else if (!start) anchor(point);
      else if (start.time !== point.time) {
        draw((list) => [
          ...list,
          [start, point].sort((a, b) => a.time - b.time),
        ]);
        anchor(null);
      }
    });
    chart
      .timeScale()
      .setVisibleLogicalRange({
        from: Math.max(
          0,
          bars.length -
            Math.min(100, Math.round(host.current!.clientWidth / 10)),
        ),
        to: bars.length + 2,
      });
    return () => chart.remove();
  }, [
    bars,
    frame,
    indicator,
    metrics,
    values,
    drawing,
    drawings,
    start,
    family,
    version,
    levels,
  ]);
  return (
    <div className="stack">
      <div className="row wrap">
        <h2>Technical analysis</h2>
        <Select
          label="Indicator"
          value={indicator}
          items={Object.keys(values)}
          onChange={select}
        />
        <button
          className="chip"
          aria-pressed={levels}
          onClick={() => showLevels(!levels)}
        >
          {levels ? "Hide" : "Show"} levels
        </button>
        <button className="chip" onClick={() => reset(version + 1)}>
          Reset view
        </button>
      </div>
      <div className="row wrap">
        <Tabs
          items={["Pan", "Level", "Trend line"]}
          value={drawing}
          set={(v) => {
            anchor(null);
            tool(v);
          }}
        />
        <button
          className="more"
          onClick={() => {
            draw([]);
            anchor(null);
          }}
        >
          Clear drawings ({drawings.length})
        </button>
        <small>
          {drawing === "Pan"
            ? "Drag or zoom · IST"
            : drawing === "Level"
              ? "Select a price on the chart"
              : start
                ? "Select a different bar to finish"
                : "Select two bars"}
        </small>
      </div>
      <div className="row wrap">
        <span className="blue">
          {indicator} · {format(current)}
        </span>
        <small>
          O {focus.open} · H {focus.high} · L {focus.low} · C {focus.close}
        </small>
      </div>
      <div
        ref={host}
        style={{ height: 420, minWidth: 0, overflow: "hidden" }}
        aria-label="Stored candle chart"
      />
      <p>
        {metrics.notes[family]}{" "}
        {current == null ? "Insufficient history or unavailable input." : ""}
      </p>
      <div className="metrics">
        {[
          ["Trend", "ADX 14"],
          ["Momentum", "RSI 14"],
          ["Volume", "Volume SMA 20"],
          ["Volatility", "Volatility 20"],
          ["Support", "Support"],
          ["Resistance", "Resistance"],
        ].map(([name, key]) => (
          <div key={name}>
            {name} · {key}
            <strong>{format(values[key])}</strong>
          </div>
        ))}
      </div>
      <div>
        <h2>Evidence score · {format(metrics.score)}</h2>
        <p>
          One vote each for trend (20 vs 50 SMA), momentum (RSI outside 45–55)
          and volume (10-bar OBV change). Votes range from −1 to +1. A score
          requires 50 bars. Missing votes are excluded. This is a directional
          summary, not a probability.
        </p>
        <div className="row wrap">
          {Object.entries(metrics.votes).map(([name, v]) => (
            <span key={name} className="badge">
              {name} {format(v)}
            </span>
          ))}
        </div>
        <p>
          Pattern checks · {metrics.patterns.join(" · ") || "No current flags"}
          {!metrics.volume_available ? " · Volume indicators unavailable" : ""}
        </p>
      </div>
      <div>
        <h2>Timeframe comparison</h2>
        {Object.entries(comparison).map(([key, r]) => (
          <div key={key} className="quote wrap">
            <b>{key}</b>
            <small>
              {r.count} bars · {r.gaps} potential gaps{" "}
              {r.stale ? "· stale or missing" : ""}
            </small>
            <span>Score {format(r.score)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
