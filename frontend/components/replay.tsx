"use client";
import { measures, rankModels, type Measure } from "@/lib/model-ranks";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { init, use as register } from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { api } from "@/lib/api";
import { Panel, Select, Tabs, num, tone } from "./common";
import "./replay.css";

register([
  LineChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  CanvasRenderer,
]);
type Archive = {
  id: number;
  version: string;
  summary: {
    asset: string;
    source: string;
    instrument: string | null;
    window: number;
    horizon: number;
    from: string;
    to: string;
    holdout: string;
    status: string;
    checks: Record<string, boolean>;
  };
};
type Metrics = Record<string, number | null>;
type Score = {
  accuracy?: number;
  f1?: number;
  precision?: number;
  recall?: number;
  brier?: number;
  ece?: number;
  rmse?: number;
  mae?: number;
  n: number;
  strategy?: Metrics;
  calibration?: { count: number; confidence: number; accuracy: number }[];
};
type Point = {
  day: string;
  estimate: number | null;
  actual: number;
  predicted: number;
  observed: number;
  regimes: string[];
};
type Equity = { day: string; equity: number; drawdown: number };
type Result = {
  comparison: Record<string, Score>;
  regimes: Record<string, Score>;
  execution_error: string | null;
  execution?: {
    curve: Equity[];
    stats: Metrics;
    monthly: Record<string, number>;
    costs: Metrics;
    rolls: number;
    blocked: number;
  };
  benchmark: Equity[];
  failures: Point[];
  points: Point[];
  misses: number;
  interval_coverage: number;
  volatility: Record<string, Metrics>;
  garch_sessions: number;
};
const fmt = (v?: number | null) => (v == null ? "—" : num(v));
const pct = (v?: number) => (v == null ? "—" : num(100 * v) + "%");
function Plot({
  dates,
  lines,
}: {
  dates: string[];
  lines: Record<string, (number | null)[]>;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const chart = init(ref.current!);
    chart.setOption({
      animation: false,
      color: ["#3b82f6", "#f59e0b"],
      legend: { textStyle: { color: "#94a3b8" } },
      tooltip: {
        trigger: "axis",
        confine: true,
        valueFormatter: (v: number) => fmt(v),
      },
      grid: { left: 6, bottom: 38, top: 34, right: 12, containLabel: true },
      dataZoom: [
        { type: "inside", zoomOnMouseWheel: "ctrl" },
        { type: "slider", height: 12, bottom: 4, showDetail: false },
      ],
      xAxis: {
        type: "category",
        data: dates,
        axisLabel: { color: "#94a3b8", hideOverlap: true },
      },
      yAxis: {
        type: "value",
        scale: true,
        axisLabel: {
          color: "#94a3b8",
          formatter: (n: number) =>
            n.toLocaleString("en", { notation: "compact" }),
        },
        splitLine: { lineStyle: { color: "#8494aa30" } },
      },
      series: Object.entries(lines).map(([name, data]) => ({
        type: "line",
        name,
        data,
        showSymbol: false,
        lineStyle: { width: 1.6 },
      })),
    });
    const obs = new ResizeObserver(() => chart.resize());
    obs.observe(ref.current!);
    return () => {
      obs.disconnect();
      chart.dispose();
    };
  }, [dates, lines]);
  return <div className="replayPlot" ref={ref} />;
}
function MetricsGrid({ items }: { items: Metrics }) {
  return (
    <div className="replayStats">
      {Object.entries(items).map(([k, v]) => (
        <div key={k}>
          <small>{k.replaceAll("_", " ").replace(" pct", " %")}</small>
          <strong>{fmt(v)}</strong>
        </div>
      ))}
    </div>
  );
}
function Table({ scores }: { scores: Record<string, Score> }) {
  return (
    <div className="replayScroll">
      <table>
        <thead>
          <tr>
            {[
              "Series",
              "N",
              "Accuracy",
              "Precision",
              "Recall",
              "F1",
              "Brier",
              "MAE",
              "RMSE",
              "Net %",
              "Sharpe",
              "Drawdown %",
            ].map((v) => (
              <th key={v}>{v}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(scores).map(([name, v]) => (
            <tr key={name}>
              <td>{name}</td>
              <td>{v.n ?? "—"}</td>
              <td>{pct(v.accuracy)}</td>
              <td>{pct(v.precision)}</td>
              <td>{pct(v.recall)}</td>
              <td>{pct(v.f1)}</td>
              <td>{v.brier?.toFixed(4) ?? "—"}</td>
              <td>{fmt(v.mae)}</td>
              <td>{fmt(v.rmse)}</td>
              <td className={tone(v.strategy?.net_pct ?? 0)}>
                {fmt(v.strategy?.net_pct)}
              </td>
              <td>{fmt(v.strategy?.sharpe)}</td>
              <td>{fmt(v.strategy?.max_drawdown_pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
const labels = ["Bearish", "Sideways", "Bullish"];
function Results({ r, model }: { r: Result; model: string }) {
  const e = r.execution,
    cal = r.comparison[model].calibration;
  return (
    <>
      {r.execution_error ? (
        <Panel title="Trading results unavailable">
          <p>{r.execution_error}</p>
        </Panel>
      ) : (
        e && (
          <>
            <Panel title={model + " · Net performance"}>
              <MetricsGrid items={e.stats} />
            </Panel>
            <div className="replayPair">
              <Panel title="Equity curve">
                <Plot
                  dates={e.curve.map((x) => x.day)}
                  lines={{
                    Strategy: e.curve.map((x) => x.equity),
                    Benchmark: r.benchmark.map((x) => x.equity),
                  }}
                />
              </Panel>
              <Panel title="Drawdown · %">
                <Plot
                  dates={e.curve.map((x) => x.day)}
                  lines={{ Drawdown: e.curve.map((x) => x.drawdown) }}
                />
              </Panel>
            </div>
            <Panel title="Monthly returns · %">
              <div className="monthTiles">
                {Object.entries(e.monthly).map(([month, v]) => (
                  <div
                    key={month}
                    style={{
                      background: `rgba(${v < 0 ? "239,68,68" : "16,185,129"},${Math.min(0.55, 0.06 + Math.abs(v) / 15)})`,
                    }}
                  >
                    <small>{month}</small>
                    <b>{fmt(v)}</b>
                  </div>
                ))}
              </div>
            </Panel>
            <Panel title="Transaction costs">
              <MetricsGrid
                items={{
                  ...e.costs,
                  total: Object.values(e.costs).reduce<number>(
                    (a, b) => a + (b ?? 0),
                    0,
                  ),
                  rolls: e.rolls,
                  blocked: e.blocked,
                }}
              />
            </Panel>
          </>
        )
      )}
      <Panel title="Model comparison">
        <ModelRanks scores={r.comparison} />
        <Table scores={r.comparison} />
        <small>
          Macro averages · lower Brier and return errors are better. A dash
          indicates an unavailable or inapplicable metric.
        </small>
      </Panel>
      <div className="replayPair">
        <Panel
          title={
            r.points[0].estimate === null
              ? "Directions · 0 down / 1 flat / 2 up"
              : "Forecast vs actual · %"
          }
        >
          <Plot
            dates={r.points.map((p) => p.day)}
            lines={
              r.points[0].estimate === null
                ? {
                    Forecast: r.points.map((p) => p.predicted),
                    Actual: r.points.map((p) => p.observed),
                  }
                : {
                    Forecast: r.points.map((p) => p.estimate),
                    Actual: r.points.map((p) => p.actual),
                  }
            }
          />
        </Panel>
        <Panel title="Confidence calibration">
          {cal ? (
            <>
              <Plot
                dates={cal.map((b) => b.count + " cases")}
                lines={{
                  Confidence: cal.map((b) => b.confidence),
                  Accuracy: cal.map((b) => b.accuracy),
                }}
              />
              <small>
                Top-class calibration error {pct(r.comparison[model].ece)}
              </small>
            </>
          ) : (
            <p>This model produces point returns only.</p>
          )}
        </Panel>
      </div>
      <Panel title="Volatility and intervals">
        <MetricsGrid
          items={{
            volatility_rmse: r.volatility.volatility.rmse,
            trailing_rmse: r.volatility.trailing.rmse,
            garch_sessions: r.garch_sessions,
            coverage_pct: r.interval_coverage * 100,
          }}
        />
      </Panel>
      <Panel title="Market regimes">
        <Table scores={r.regimes} />
        <small>
          Overlapping conditions. Zero observations can reflect missing event
          data.
        </small>
      </Panel>
      <Panel title={r.misses + " missed directions · largest errors"}>
        <div className="replayScroll">
          <table>
            <thead>
              <tr>
                {[
                  "Day",
                  "Direction",
                  "Observed",
                  "Forecast %",
                  "Actual %",
                  "Conditions",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.failures.map((p) => (
                <tr key={p.day}>
                  <td>{p.day}</td>
                  <td>{labels[p.predicted]}</td>
                  <td>{labels[p.observed]}</td>
                  <td>{fmt(p.estimate)}</td>
                  <td>{fmt(p.actual)}</td>
                  <td>{p.regimes.join(" · ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}
const defaults = {
  capital: 1000000,
  allocation: 0.8,
  threshold: 0.25,
  confidence: 0.5,
  participation: 0.01,
  slippage_bps: 5,
};
const models = [
  "Ensemble",
  "Random Forest",
  "XGBoost",
  "LightGBM",
  "CatBoost",
  "Random walk",
  "Historical mean",
  "Momentum",
  "Linear",
  "Logistic",
  "Class prior",
];
function Desk({ run }: { run: Archive }) {
  const a = run.summary;
  const [settings, update] = useState({
    ...defaults,
    start: "",
    end: "",
    model: "Ensemble",
    period: "development",
  });
  const [args, apply] = useState(settings);
  const q = useQuery({
    queryKey: ["replay", run.id, args],
    queryFn: () =>
      api<Result>("replays/" + run.id, "", "POST", {
        ...args,
        start: args.start || null,
        end: args.end || null,
      }),
    retry: false,
  });
  return (
    <>
      <Panel title={"Historical reconstruction · " + a.source}>
        <small>
          {a.from} – {a.to} · Holdout starts {a.holdout} ·{" "}
          {a.instrument ?? "No execution tape"} · {run.version}
        </small>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            apply(settings);
          }}
        >
          <Tabs
            items={["development", "holdout"]}
            value={settings.period}
            set={(period) =>
              update({ ...settings, period, start: "", end: "" })
            }
          />
          <div className="replayFields">
            <label>
              Model
              <Select
                label="Model"
                value={settings.model}
                items={models}
                onChange={(model) => update({ ...settings, model })}
              />
            </label>
            {(["start", "end"] as const).map((k) => (
              <label key={k}>
                {k}
                <input
                  type="date"
                  min={a.from}
                  max={a.to}
                  value={settings[k]}
                  onChange={(e) => update({ ...settings, [k]: e.target.value })}
                />
              </label>
            ))}
            {(Object.keys(defaults) as (keyof typeof defaults)[]).map((k) => (
              <label key={k}>
                {k === "threshold" ? "Min return %" : k.replaceAll("_", " ")}
                <input
                  required
                  type="number"
                  step="any"
                  min="0"
                  value={settings[k]}
                  onChange={(e) =>
                    update({ ...settings, [k]: Number(e.target.value) })
                  }
                />
              </label>
            ))}
          </div>
          <small>
            Allocation, confidence and participation use fractions. Maximum
            participation is 0.25. Capital uses the execution instrument’s
            currency. Probability and return filters apply where available.
          </small>
          <button className="runReplay" type="submit">
            Apply strategy
          </button>
        </form>
      </Panel>
      <Panel title={"Fixed ensemble holdout · " + a.status}>
        <details>
          <summary>Validation criteria · default strategy only</summary>
          {Object.entries(a.checks).map(([k, v]) => (
            <p key={k}>
              <span className={v ? "up" : "down"}>{v ? "Pass" : "Fail"}</span> ·{" "}
              {k}
            </p>
          ))}
        </details>
      </Panel>
      <b>
        {args.model} · {args.period} · {args.start || "First date"} –{" "}
        {args.end || "Last date"}
      </b>
      {q.isPending ? (
        <p>Replaying positions…</p>
      ) : q.isError ? (
        <p role="alert">{q.error.message}</p>
      ) : (
        <Results r={q.data} model={args.model} />
      )}
    </>
  );
}
export default function Replay() {
  const q = useQuery({
    queryKey: ["replayIndex"],
    queryFn: () => api<Archive[]>("replays"),
  });
  const [asset, choose] = useState(""),
    [id, set] = useState(0);
  const assets = [...new Set(q.data?.map((r) => r.summary.asset))];
  const runs =
    q.data?.filter((r) => r.summary.asset === (asset || assets[0])) ?? [];
  const run = runs.find((r) => r.id === id) ?? runs[0];
  return (
    <div className="replay">
      <Panel title="Walk-forward research">
        {q.isPending ? (
          "Checking archives…"
        ) : q.isError ? (
          <p role="alert">{q.error.message}</p>
        ) : !run ? (
          <>
            <p>
              No replay recorded. Import timestamped market history and run the
              offline evaluator.
            </p>
            <code>
              docker compose run --rm --build --entrypoint python trainer -m
              machine_learning.backtest --asset &quot;NIFTY 50&quot; --horizon 1
            </code>
          </>
        ) : (
          <div className="row wrap">
            <Select
              label="Replay asset"
              items={assets}
              value={run.summary.asset}
              onChange={(v) => {
                choose(v);
                set(0);
              }}
            />
            <select
              aria-label="Archive"
              value={run.id}
              onChange={(e) => set(Number(e.target.value))}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.summary.horizon}D ·{" "}
                  {r.summary.window
                    ? "Rolling " + r.summary.window
                    : "Expanding"}{" "}
                  · #{r.id}
                </option>
              ))}
            </select>
          </div>
        )}
      </Panel>
      {run && <Desk run={run} key={run.id} />}
    </div>
  );
}
type Issued = {
  id: number;
  issued: string;
  version: string;
  record: {
    asset: string;
    horizon: number;
    prediction: {
      current_price: number;
      expected_price: number;
      expected_return: number;
    };
  };
};
export function History() {
  const [pages, set] = useState<number[]>([]);
  const q = useQuery({
    queryKey: ["issued", pages.at(-1)],
    queryFn: () =>
      api<Issued[]>(
        "issued-forecasts?limit=26" +
          (pages.length ? "&before=" + pages.at(-1) : ""),
      ),
  });
  return (
    <div className="replay">
      <Panel title="Original forecasts · Experimental">
        <small>
          As published, including stale forecasts. Historical reconstructions
          are excluded.
        </small>
        {q.isPending ? (
          "Loading…"
        ) : q.isError ? (
          <p role="alert">{q.error.message}</p>
        ) : !q.data.length ? (
          <p>No forecasts issued yet.</p>
        ) : (
          <>
            <div className="replayScroll">
              <table>
                <thead>
                  <tr>
                    {[
                      "Issued (UTC)",
                      "Asset",
                      "Sessions",
                      "Close",
                      "Expected",
                      "Return %",
                      "Version",
                    ].map((k) => (
                      <th key={k}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {q.data.slice(0, 25).map((v) => (
                    <tr key={v.id}>
                      <td>{v.issued}</td>
                      <td>{v.record.asset}</td>
                      <td>{v.record.horizon}</td>
                      <td>{fmt(v.record.prediction.current_price)}</td>
                      <td>{fmt(v.record.prediction.expected_price)}</td>
                      <td>{fmt(v.record.prediction.expected_return)}</td>
                      <td>{v.version}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <button
              disabled={!pages.length}
              onClick={() => set(pages.slice(0, -1))}
            >
              Newer
            </button>{" "}
            <button
              disabled={q.data.length <= 25}
              onClick={() => set([...pages, q.data[24].id])}
            >
              Older
            </button>
          </>
        )}
      </Panel>
    </div>
  );
}

function ModelRanks({ scores }: { scores: Record<string, Score> }) {
  const [metric, setMetric] = useState<Measure>("accuracy");
  const [minimum, setMinimum] = useState(1);
  const ranking = rankModels(scores,metric,minimum);
  const ratio = metric === "accuracy" || metric === "f1";
  return (
    <section className="rankBoard" aria-label="Replay leaderboard">
      <div className="replayFields">
        <label>Rank by
          <select value={metric} onChange={e => setMetric(e.target.value as Measure)}>
            {Object.entries(measures).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select>
        </label>
        <label>Minimum observations
          <select value={minimum} onChange={e => setMinimum(Number(e.target.value))}>
            {[1, 30, 100, 250, 500].map(n => <option key={n}>{n}</option>)}
          </select>
        </label>
      </div>
      <small>{ratio ? "Higher" : "Lower"} is better · Selected replay only · {ranking.length} ranked</small>
      {!ranking.length && <p>No series has this metric at the selected sample size.</p>}
      {ranking.map(item => (
        <div className="rankLine" key={item.name}>
          <strong>#{item.rank}</strong>
          <b>{item.name}</b>
          <small>n = {item.n}</small>
          <span>{ratio ? pct(item.value) : item.value.toFixed(4)}</span>
        </div>
      ))}
      {new Set(ranking.map(item => item.n)).size > 1 && (
        <p className="amber">Sample sizes differ. Check coverage before comparing these scores.</p>
      )}
      <small>Historical scores include baselines. Rankings use unrounded values and do not establish future performance.</small>
    </section>
  );
}
