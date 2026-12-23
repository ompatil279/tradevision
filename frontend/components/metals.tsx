"use client";
import { useRef, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { init, use as register } from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { RefreshCw, Download } from "lucide-react";
import { api } from "@/lib/api";
import { Panel, Select, Empty, Tabs, num, tone } from "./common";
import "./metals.css";

register([
  LineChart,
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
  CanvasRenderer,
]);
type Point = [string, number];
type Series = {
  name: string;
  unit: string;
  basis: string;
  points: Point[];
  vol: number | null;
  stale: boolean;
};
type Metal = {
  series: Series[];
  unit: string;
  reference: string;
  features: {
    sentiment: number | null;
    mentions: number;
    balance_moz?: number | null;
    geo_risk: number | null;
  };
  drivers: {
    key: string;
    label: string;
    unit: string;
    stale: boolean;
    delta: number | null;
    reading: null | { value: number; source: string; observed: string };
  }[];
  season: { period: string; return_pct: number }[];
  season_source: string | null;
  comparison: {
    stale: boolean;
    rate: null | { value: number; observed: string; source: string };
    converted: Point[];
    local: {
      name: string;
      stale: boolean;
      price: number;
      observed: string;
      reference: number | null;
      spread_pct: number | null;
    }[];
    impact: null | {
      start: string;
      end: string;
      fx: number;
      metal: number;
      net: number;
    };
  };
};
type Report = {
  at: string;
  metals: Record<string, Metal>;
  ratios: {
    value: number;
    observed: string;
    basis: string;
    stale: boolean;
    sources: string[];
  }[];
  events: {
    id: number;
    title: string;
    severity: number;
    at: string;
    source: string;
  }[];
};
const names = ["Gold", "Silver"];
const fmt = (v?: number | null, suffix = "") =>
  v == null ? "Unavailable" : num(v) + suffix;
const date = (s: string) => s.slice(0, 10);
function Plot({ line, color }: { line: Series; color: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current!;
    const chart = init(el);
    const monthly = line.basis === "MONTHLY";
    chart.setOption({
      animation: false,
      grid: { left: 6, right: 10, top: 14, bottom: 48, containLabel: true },
      tooltip: { trigger: "axis", confine: true, renderMode: "richText" },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: line.points.map(([d]) =>
          monthly ? d.slice(0, 7) : d.slice(0, 16).replace("T", " "),
        ),
        axisLabel: {
          color: "#8193ad",
          hideOverlap: true,
          formatter: (s: string) => s.slice(0, 10),
        },
      },
      yAxis: {
        type: "value",
        scale: true,
        axisLabel: { color: "#8193ad" },
        splitLine: { lineStyle: { color: "#8193ad26" } },
      },
      dataZoom: [
        {
          type: "inside",
          zoomOnMouseWheel: "ctrl",
          startValue: Math.max(0, line.points.length - (monthly ? 120 : 252)),
          endValue: line.points.length - 1,
        },
        {
          type: "slider",
          height: 19,
          bottom: 6,
          startValue: Math.max(0, line.points.length - (monthly ? 120 : 252)),
          endValue: line.points.length - 1,
          borderColor: "#8193ad44",
          showDetail: false,
        },
      ],
      series: [
        {
          name: line.unit,
          type: "line",
          data: line.points.map(([, v]) => v),
          showSymbol: line.points.length < 3,
          itemStyle: { color },
          lineStyle: { width: 2 },
          areaStyle: { opacity: 0.055 },
        },
      ],
    });
    const watcher = new ResizeObserver(() => chart.resize());
    watcher.observe(el);
    return () => {
      watcher.disconnect();
      chart.dispose();
    };
  }, [line, color]);
  return <div ref={box} style={{ height: 235, overflow: "hidden" }} />;
}
function History({ title, m }: { title: string; m: Metal }) {
  const [choice, set] = useState("");
  const line =
    m.series.find((s) => s.name === choice) ??
    m.series.find((s) => s.basis === "MONTHLY") ??
    m.series[0];
  const last = line?.points.at(-1);
  return (
    <Panel
      title={title + " price"}
      action={
        line && (
          <Select
            label={title + " price basis"}
            value={line.name}
            onChange={set}
            items={m.series.map((s) => s.name)}
          />
        )
      }
    >
      {line && last ? (
        <>
          <div className="row wrap">
            <strong className="metalValue">{num(last[1])}</strong>
            {line.unit}
            <small>
              {line.stale ? "Stale · " : ""}
              {last[0]
                .slice(0, line.basis === "MONTHLY" ? 7 : 16)
                .replace("T", " ")}
            </small>
          </div>
          <Plot line={line} color={title === "Gold" ? "#e5a22b" : "#77a9ee"} />
          <div className="levels">
            <span>
              Annualised volatility ·{" "}
              {line.basis === "MONTHLY" ? "12 months" : "20 sessions"}
            </span>
            <strong>{fmt(line.vol, "%")}</strong>
          </div>
        </>
      ) : (
        <Empty>No stored {title.toLowerCase()} price history</Empty>
      )}
    </Panel>
  );
}
function India({ title, m }: { title: string; m: Metal }) {
  const { converted, impact, local, rate, stale } = m.comparison;
  const last = converted.at(-1);
  return (
    <Panel title={title + " in India"} action={<small>{m.unit}</small>}>
      <div className="levels">
        <span>Converted reference</span>
        <strong>{fmt(last?.[1])}</strong>
      </div>
      <small>
        {stale ? "Stale · " : ""}
        {m.reference} · {last ? date(last[0]) : "No aligned FX rate"} · excludes
        duties and premiums
      </small>
      {rate && (
        <small>
          USD/INR {rate.value.toFixed(4)} · {rate.source} ·{" "}
          {date(rate.observed)}
        </small>
      )}
      {local.map((q) => (
        <div className="metalRow" key={q.name}>
          <span>
            {q.name}
            <small>
              {q.stale ? "Stale · " : ""}
              {date(q.observed)} · reference {fmt(q.reference)}
            </small>
          </span>
          <b>
            {num(q.price)}
            <small>Gap {fmt(q.spread_pct, "%")}</small>
          </b>
        </div>
      ))}
      {["Indian spot", "MCX futures", "Physical retail"]
        .filter((k) => !local.some((q) => q.name.startsWith(k)))
        .map((k) => (
          <div className="metalRow" key={k}>
            {k}
            <small>Unavailable</small>
          </div>
        ))}
      <div className="metalRow">
        Currency impact
        <b className={tone(impact?.fx ?? 0)}>{fmt(impact?.fx)}</b>
      </div>
      <small>
        {impact
          ? date(impact.start) +
            " → " +
            date(impact.end) +
            " · Metal " +
            num(impact.metal) +
            " · Net " +
            num(impact.net)
          : "Requires two matched prices and FX rates."}
      </small>
    </Panel>
  );
}
function Seasons({ report }: { report: Report }) {
  const [name, set] = useState("Gold");
  const [years, range] = useState("5 years");
  const m = report.metals[name.toUpperCase()];
  const cells = new Map(m.season.map((s) => [s.period, s.return_pct]));
  const rows = Array.from(new Set(m.season.map((s) => s.period.slice(0, 4))))
    .reverse()
    .slice(0, parseInt(years) || undefined);
  const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  return (
    <Panel
      title="Seasonality · monthly change (%)"
      action={
        <div className="row wrap">
          <Tabs items={names} value={name} set={set} />
          <Select
            label="Seasonality range"
            items={["5 years", "10 years", "All years"]}
            value={years}
            onChange={range}
          />
        </div>
      }
    >
      {rows.length ? (
        <>
          <div className="metalHeat">
            <table>
              <thead>
                <tr>
                  <th>Year</th>
                  {months.map((m) => (
                    <th key={m}>{m}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((y) => (
                  <tr key={y}>
                    <th>{y}</th>
                    {months.map((m, i) => {
                      const v = cells.get(
                        y + "-" + String(i + 1).padStart(2, "0"),
                      );
                      return (
                        <td
                          key={m}
                          style={
                            v == null
                              ? {}
                              : {
                                  backgroundColor:
                                    "color-mix(in srgb, var(" +
                                    (v < 0 ? "--red" : "--green") +
                                    ") " +
                                    Math.min(62, Math.abs(v) * 5) +
                                    "%, transparent)",
                                }
                          }
                        >
                          {v == null ? "—" : v.toFixed(2)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <small>
            {m.season_source} · Change between consecutive monthly averages.
            Dashes indicate missing observations.
          </small>
        </>
      ) : (
        <Empty>Monthly history unavailable</Empty>
      )}
    </Panel>
  );
}
function Drivers({ m, title }: { m: Metal; title: string }) {
  const [mode, set] = useState("All");
  const items = m.drivers.filter((d) => mode === "All" || d.reading);
  return (
    <Panel
      title={title + " drivers"}
      action={<Tabs items={["All", "Reported"]} value={mode} set={set} />}
    >
      {title === "Silver" && (
        <div className="metalRow">
          Supply less demand<b>{fmt(m.features.balance_moz, " Moz")}</b>
        </div>
      )}
      {!items.length && <Empty>No reported drivers</Empty>}
      {items.map(({ key, label, reading: r, unit, stale, delta }) => (
        <div key={key} className="metalRow">
          <span>
            {label}
            {r && (
              <small>
                {r.source} · {date(r.observed)}
                {stale ? " · Stale" : ""}
              </small>
            )}
          </span>
          {r ? (
            <b>
              {num(r.value)} {unit}
              {delta != null && (
                <small>
                  vs prior {delta > 0 ? "+" : ""}
                  {num(delta)}
                </small>
              )}
            </b>
          ) : (
            <small>Unavailable</small>
          )}
        </div>
      ))}
    </Panel>
  );
}
export default function Metals() {
  const [metal, set] = useState("Gold");
  const [horizon, choose] = useState("1");
  const query = useQuery({
    queryKey: ["metals"],
    queryFn: () => api<Report>("metals/dashboard"),
    refetchInterval: 300000,
    retry: 1,
  });
  const d = query.data;
  if (!d)
    return (
      <div className="metalsDesk">
        <Panel title="Precious metals">
          {query.isError ? (
            <button onClick={() => query.refetch()}>
              Data unavailable · Retry
            </button>
          ) : (
            "Loading stored observations…"
          )}
        </Panel>
      </div>
    );
  const both = names.map((title) => ({
    title,
    m: d.metals[title.toUpperCase()],
  }));
  return (
    <div className="metalsDesk stack">
      <div className="levels">
        <span className="muted">
          Stored observations · {d.at.slice(0, 16).replace("T", " ")} UTC{" "}
          {query.isError && " · Refresh failed"}
        </span>
        <button
          aria-label="Refresh metals"
          disabled={query.isFetching}
          onClick={() => query.refetch()}
        >
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>
      {!both.some(({ m }) => m.series.length > 0) && (
        <div className="notice">
          No prices imported. Run{" "}
          <code>
            docker compose exec backend python -m backend.metal_data public
          </code>
        </div>
      )}
      <div className="metalStrip">
        {both.map(({ m, title }) => {
          const q = m.series.find((s) => s.basis === "QUOTE");
          const p = q?.points.at(-1);
          return (
            <Panel key={title} title={title + " · indicative"}>
              <strong className="metalValue">{fmt(p?.[1])}</strong>{" "}
              <span style={{ whiteSpace: "nowrap" }}>{q?.unit}</span>
              <small>
                {q && p
                  ? (q.stale ? "Stale · " : "") +
                    q.name.split(" · ").slice(1).join(" · ") +
                    " · " +
                    p[0].slice(0, 16).replace("T", " ")
                  : "No indicative quote"}
              </small>
            </Panel>
          );
        })}
        <Panel title="Gold / silver">
          {d.ratios.length ? (
            d.ratios.map((r) => (
              <div
                key={r.basis}
                title={r.sources.join(" / ")}
                className="levels"
              >
                <small>
                  {r.stale ? "Stale · " : ""}
                  {r.basis} ·{" "}
                  {r.basis.endsWith("average")
                    ? r.observed.slice(0, 7)
                    : date(r.observed)}
                </small>
                <strong>{num(r.value)}×</strong>
              </div>
            ))
          ) : (
            <small>No matching observations</small>
          )}
        </Panel>
      </div>
      <div className="metalPair">
        {both.map((p) => (
          <History key={p.title} {...p} />
        ))}
      </div>
      <div className="metalPair">
        {both.map((p) => (
          <India key={p.title} {...p} />
        ))}
      </div>
      <Seasons report={d} />
      <div className="metalPair">
        <Panel title="Commodity sentiment" link="news">
          {both.map(({ title, m }) => (
            <div className="metalRow" key={title}>
              {title} · {m.features.mentions} mentions
              <b className={tone(m.features.sentiment ?? 0)}>
                {fmt(m.features.sentiment)}
              </b>
            </div>
          ))}
          <small>
            Last seven days · −1 to +1 · weighted by event and recency
          </small>
        </Panel>
        <Panel title="Major global events" link="geopolitics">
          <div className="levels">
            Geopolitical risk{" "}
            <b>{fmt(d.metals.GOLD.features.geo_risk, " / 100")}</b>
          </div>
          {d.events.map((e) => (
            <div key={e.id} className="metalRow">
              <span>
                {e.title}
                <small>
                  {date(e.at)} · {e.source}
                </small>
              </span>
              <b>{e.severity}/5</b>
            </div>
          ))}
          {!d.events.length && (
            <small>No recorded events in the past 30 days</small>
          )}
        </Panel>
      </div>
      <div className="metalPair">
        {both.map((p) => (
          <Drivers key={p.title} {...p} />
        ))}
      </div>
      <Panel title="Historical training data">
        <div className="row wrap">
          <Select
            label="Dataset metal"
            items={names}
            value={metal}
            onChange={set}
          />
          <select
            aria-label="Trading sessions"
            value={horizon}
            onChange={(e) => choose(e.target.value)}
          >
            {[
              "1 · Next session",
              "3 · Three sessions",
              "5 · Week",
              "21 · Month",
              "63 · Three months",
            ].map((s) => (
              <option key={s} value={s.split(" ")[0]}>
                {s}
              </option>
            ))}
          </select>
          <a
            className="blue"
            href={
              "/api/v1/metals/dataset?metal=" +
              metal.toUpperCase() +
              "&horizon=" +
              horizon
            }
            download
          >
            <Download size={15} />
            Export JSON
          </a>
        </div>
        <small>
          {!d.metals[metal.toUpperCase()].series.some((s) => s.basis === "SPOT")
            ? "Daily spot closes unavailable. Export contains no rows."
            : "Only consecutive sessions with observed outcomes qualify."}{" "}
          Historical returns only. Forecasting is disabled.
        </small>
      </Panel>
    </div>
  );
}
