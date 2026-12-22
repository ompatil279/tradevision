import { useEffect, useRef, useState } from "react";
import {
  createChart,
  ColorType,
  CandlestickSeries,
  LineSeries,
  HistogramSeries,
  type UTCTimestamp,
} from "lightweight-charts";
import {
  CandlestickChart,
  ChartLine,
  Maximize2,
  Minimize2,
  RotateCcw,
} from "lucide-react";
import { candles, periods } from "@/lib/mock-data";
import { Delta, Favorite, num, Select, Tabs, type Desk } from "./common";

export default function PriceChart({ desk }: { desk: Desk }) {
  const { symbol, data, light } = desk;
  const item = data.instruments.find((a) => a.symbol === symbol)!;
  const host = useRef<HTMLDivElement>(null),
    legend = useRef<HTMLDivElement>(null);
  const [period, setPeriod] = useState("1D"),
    [line, setLine] = useState(false),
    [expanded, expand] = useState(false),
    [reset, setReset] = useState(0);
  useEffect(() => {
    const container = host.current!,
      info = legend.current!;
    const chart = createChart(container, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: light ? "#536581" : "#91a1b8",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: light ? "#edf2f7" : "#1c2739" },
        horzLines: { color: light ? "#edf2f7" : "#1f2a3b" },
      },
      rightPriceScale: {
        borderVisible: false,
        scaleMargins: { top: 0.08, bottom: 0.26 },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: !["1D", "1W"].includes(period),
        secondsVisible: false,
      },
    });
    const bars = candles(item, period).map((b) => ({
      ...b,
      time: (b.time + 19800) as UTCTimestamp,
    }));
    const green = "#10B981",
      red = "#EF4444";
    const options = {
      priceLineColor: line ? "#3b82f6" : item.change < 0 ? red : green,
      lastValueVisible: true,
    };
    if (line) {
      const s = chart.addSeries(LineSeries, {
        ...options,
        color: "#3b82f6",
        lineWidth: 2,
      });
      s.setData(bars.map((b) => ({ time: b.time, value: b.close })));
    } else {
      chart
        .addSeries(CandlestickSeries, {
          ...options,
          upColor: green,
          downColor: red,
          borderVisible: false,
          wickUpColor: green,
          wickDownColor: red,
        })
        .setData(bars);
    }
    const volume = chart.addSeries(HistogramSeries, {
      priceScaleId: "vol",
      lastValueVisible: false,
      priceLineVisible: false,
      priceFormat: { type: "volume" },
    });
    volume
      .priceScale()
      .applyOptions({ scaleMargins: { top: 0.81, bottom: 0 } });
    volume.setData(
      bars.map((b) => ({
        time: b.time,
        value: b.volume,
        color: (b.open > b.close ? red : green) + "85",
      })),
    );
    const update = (b: (typeof bars)[number]) => {
      info.textContent = [
        "O " + num(b.open),
        "H " + num(b.high),
        "L " + num(b.low),
        "C " + num(b.close),
        "Vol " + (b.volume / 1000).toFixed(1) + "K",
      ].join("    ");
    };
    update(bars.at(-1)!);
    chart.subscribeCrosshairMove((e) =>
      update(bars.find((b) => b.time === e.time) ?? bars.at(-1)!),
    );
    chart.timeScale().setVisibleLogicalRange({
      from:
        bars.length -
        Math.min(71, Math.max(32, Math.floor(container.clientWidth / 9))),
      to: bars.length + 1,
    });
    return () => chart.remove();
  }, [period, line, item, light, reset, expanded]);
  useEffect(() => {
    function escape(e: KeyboardEvent) {
      if (e.key === "Escape") expand(false);
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, []);
  return (
    <section
      className={"panel chart " + (expanded ? "expanded" : "")}
      aria-label="Price chart"
    >
      <div className="row wrap">
        <Select
          label="Chart instrument"
          value={symbol}
          items={data.instruments.map((a) => a.symbol)}
          onChange={desk.open}
        />
        <Favorite desk={desk} s={symbol} />
        <strong className="price">{num(item.price)}</strong>
        <Delta n={item.change} />
        <span className="muted">{item.unit}</span>
        <button
          className="end"
          title={expanded ? "Restore chart" : "Expand chart"}
          onClick={() => expand(!expanded)}
        >
          {expanded ? <Minimize2 /> : <Maximize2 />}
        </button>
      </div>
      <div className="row tools">
        <Tabs items={periods} value={period} set={setPeriod} />
        <button
          className="end"
          title="Candlesticks"
          aria-pressed={!line}
          onClick={() => setLine(false)}
        >
          <CandlestickChart />
        </button>
        <button
          title="Line chart"
          aria-pressed={line}
          onClick={() => setLine(true)}
        >
          <ChartLine />
        </button>
        <button title="Reset zoom" onClick={() => setReset(reset + 1)}>
          <RotateCcw />
        </button>
      </div>
      <div className="legend" ref={legend} />
      <div className="plot" ref={host} />
    </section>
  );
}
