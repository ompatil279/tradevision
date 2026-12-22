"use client";
import { useState } from "react";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import {
  Globe2,
  Download,
  RefreshCw,
  ArrowRight,
  CalendarDays,
  Info,
  Activity,
  Landmark,
  MoveRight,
} from "lucide-react";
import { Panel, Empty, Tabs, num, tone } from "./common";
import { api } from "@/lib/api";
import "./global.css";

type Measure = {
  key: string;
  name: string;
  group: string;
  unit: string;
  change_unit: string;
  value: number | null;
  change: number | null;
  status: string;
  source: string | null;
  observed_at: string | null;
  published_at: string | null;
  available_at: string | null;
  timing: string | null;
};
type Cell = { n: number; r: number | null };
type Report = {
  series: Measure[];
  cutoff: string;
  demo: boolean;
  closed: boolean;
  report: string[];
  matrix: Record<string, Record<number, Cell>>;
  rolling: (Cell & { day: string })[];
  lags: Record<string, Cell>;
  sessions: number;
  last_session: string | null;
  sentiment: number | null;
  constituents: number;
  focus: string;
  window: number;
  regime: {
    trend: string;
    volatility: string;
    risk: string;
    crisis: boolean | null;
    annualized: number | null;
    return20: number | null;
    drawdown: number | null;
  };
  calendar: {
    key: string;
    scheduled: boolean;
    revision?: boolean;
    period?: string;
    source: string;
    time: string;
    value: number | null;
    timing?: string;
  }[];
};
const windows = [7, 30, 90, 252, 756];
const horizons = ["7D", "30D", "90D", "1Y", "3Y"];
const centers: [string, number, number, number, number][] = [
  ["SPX", -74, 40.7, -50, 15],
  ["TSX", -79, 43.7, -47, -25],
  ["IBOV", -46, -23, 20, 15],
  ["FTSE", -0.1, 51.5, -52, -12],
  ["DAX", 8.7, 50, 45, -30],
  ["JSE", 28, -26, 0, 24],
  ["NIFTY", 72.8, 19, -39, 12],
  ["HSI", 114, 22, -18, 22],
  ["NIKKEI", 139.7, 35.7, -6, -22],
  ["ASX", 151, -34, -12, 20],
];
const date = (s: string | null) =>
  s
    ? new Date(s).toLocaleString("en-GB", {
        timeZone: "Asia/Kolkata",
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }) + " IST"
    : "—";
const fmt = (v: number | null, unit = "") => (v == null ? "—" : num(v) + unit);
const sign = (v: number | null, unit: string) =>
  v == null ? "—" : (v > 0 ? "+" : "") + fmt(v, unit);
function change(row: Measure) {
  return (
    <span
      className={row.status === "current" ? tone(row.change ?? 0) : "muted"}
    >
      {sign(row.change, row.change_unit === "%" ? "%" : " " + row.change_unit)}
    </span>
  );
}
function plotColor(r: number | null) {
  return r == null
    ? "var(--bg)"
    : `color-mix(in srgb, ${r >= 0 ? "var(--green)" : "var(--red)"} ${15 + 65 * Math.abs(r)}%,var(--card))`;
}

function World({
  data,
  choose,
}: {
  data: Report;
  choose: (k: string) => void;
}) {
  const picked = data.series.find((s) => s.key === data.focus)!;
  return (
    <Panel
      title="World markets"
      icon={<Globe2 />}
      action={
        <select
          aria-label="Inspect series"
          value={data.focus}
          onChange={(e) => choose(e.target.value)}
        >
          {data.series.map((s) => (
            <option value={s.key} key={s.key}>
              {s.name}
            </option>
          ))}
        </select>
      }
    >
      <div className="geo-scroll">
        <div className="atlas" aria-label="Market centres">
          {centers.map(([key, lon, lat, x, y]) => {
            const row = data.series.find((s) => s.key === key)!;
            return (
              <div
                className="place"
                key={key}
                style={{
                  left: (lon + 180) / 3.6 + "%",
                  top: (((90 - lat) * 1000) / 360 - 12) / 4 + "%",
                }}
              >
                <button
                  aria-label={"Inspect " + row.name}
                  aria-pressed={key === data.focus}
                  style={{ left: x, top: y }}
                  onClick={() => choose(key)}
                >
                  {key}
                  {change(row)}
                </button>
              </div>
            );
          })}
        </div>
      </div>
      <div className="geo-detail">
        <strong>{picked.name}</strong>
        <b>
          {fmt(picked.value)} {picked.value !== null ? picked.unit : ""}
        </b>
        {change(picked)}
        <small>
          {picked.status} · {picked.source ?? "No source loaded"}
        </small>
      </div>
      {picked.source && (
        <small>
          Observed {date(picked.observed_at)} ·{" "}
          {picked.timing === "retrieved"
            ? "Retrieved"
            : picked.timing === "vintage-day"
              ? "Vintage cutoff"
              : "Published"}{" "}
          {date(picked.published_at)} · Available {date(picked.available_at)}
        </small>
      )}
    </Panel>
  );
}

function Trend({ data }: { data: Report }) {
  const [index, select] = useState(-1);
  const rows = data.rolling,
    active = rows[index] ?? rows.at(-1);
  if (!rows.some((s) => s.r !== null))
    return <p>Insufficient paired history for this window.</p>;
  return (
    <div>
      <svg
        viewBox="0 0 400 94"
        className="globalTrend"
        aria-label="Rolling correlation, minus one to plus one"
      >
        {[5, 47, 89].map((y) => (
          <path
            key={y}
            d={"M0 " + y + "H400"}
            stroke="var(--stroke)"
            strokeDasharray="3 3"
          />
        ))}
        {rows.map((row, i) => {
          const prev = rows[i - 1],
            step = 390 / Math.max(1, rows.length - 1),
            x = 5 + i * step;
          if (row.r == null) return null;
          return (
            <g key={row.day}>
              {prev?.r != null && (
                <line
                  x1={x - step}
                  y1={47 - 42 * prev.r}
                  x2={x}
                  y2={47 - 42 * row.r}
                  stroke="var(--blue)"
                  strokeWidth="1.8"
                />
              )}
              <circle
                cx={x}
                cy={47 - 42 * row.r}
                r={row === active ? 3 : 1.5}
                fill="var(--blue)"
              />
              <rect
                x={x - step / 2}
                width={step}
                height="94"
                fill="transparent"
                onPointerEnter={() => select(i)}
              />
            </g>
          );
        })}
      </svg>
      <small>
        {active?.day} · r {fmt(active?.r ?? null)} · {active?.n} pairs
      </small>
    </div>
  );
}
function Relationships({
  data,
  pick,
}: {
  data: Report;
  pick: (k: string, w: number) => void;
}) {
  const [group, setGroup] = useState("Equities");
  const [text, setText] = useState("");
  const rows = data.series.filter(
    (r) =>
      (group === "All" || r.group === group) &&
      (r.name + " " + r.key).toLowerCase().includes(text.toLowerCase()),
  );
  return (
    <div className="globalSplit">
      <Panel
        title="Correlation with NIFTY 50"
        icon={<Activity />}
        action={
          <select
            aria-label="Heatmap group"
            value={group}
            onChange={(e) => setGroup(e.target.value)}
          >
            {["All", ...new Set(data.series.map((r) => r.group))].map((g) => (
              <option key={g}>{g}</option>
            ))}
          </select>
        }
      >
        <div className="row wrap">
          <input
            aria-label="Search heatmap"
            placeholder="Filter series"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <small>
            −1 <i className="spectrum" /> +1
          </small>
        </div>
        <div className="geo-scroll matrix">
          <div className="matrixRow">
            <small>Pre-open input</small>
            {horizons.map((s) => (
              <b key={s}>{s}</b>
            ))}
          </div>
          {rows.map((row) => (
            <div key={row.key} className="matrixRow">
              <span title={row.name}>
                {row.key === "NIFTY" ? "NIFTY prior" : row.key}
              </span>
              {windows.map((w, i) => {
                const cell = data.matrix[row.key][w];
                return (
                  <button
                    key={w}
                    aria-label={row.key + " " + horizons[i]}
                    title={row.name + " · " + cell.n + " pairs"}
                    aria-pressed={data.focus === row.key && data.window === w}
                    style={{ background: plotColor(cell.r) }}
                    onClick={() => pick(row.key, w)}
                  >
                    {fmt(cell.r)}
                  </button>
                );
              })}
            </div>
          ))}
          {!rows.length && <Empty />}
        </div>
        <p>
          Returns and economic changes known by 08:45 IST vs that session’s
          close-to-close return. 1Y and 3Y use 252 and 756 sessions. A dash
          means incomplete history, fewer than five pairs or constant inputs.
        </p>
      </Panel>
      <Panel
        title={data.focus + " · lead and lag"}
        action={
          <select
            aria-label="Correlation window"
            value={data.window}
            onChange={(e) => pick(data.focus, Number(e.target.value))}
          >
            {windows.map((w, i) => (
              <option key={w} value={w}>
                {horizons[i]}
              </option>
            ))}
          </select>
        }
      >
        <small>Rolling Pearson r · up to 60 session endpoints</small>
        <Trend data={data} key={data.focus + data.window} />
        <div className="lagRows">
          {[-3, -2, -1, 0, 1, 2, 3].map((l) => {
            const c = data.lags[l];
            return (
              <div key={l} className="lag">
                <span>
                  {l === 0 ? "Same day" : (l > 0 ? "+" : "") + l + "d"}
                </span>
                <div>
                  <i
                    style={{
                      left: Math.min(50, 50 + (c.r ?? 0) * 50) + "%",
                      width: Math.abs(c.r ?? 0) * 50 + "%",
                      background:
                        (c.r ?? 0) > 0 ? "var(--green)" : "var(--red)",
                    }}
                  />
                </div>
                <b>{fmt(c.r)}</b>
                <small>n {c.n}</small>
              </div>
            );
          })}
        </div>
        <p>
          Positive offsets place the input before NIFTY. Negative offsets look
          backward and cannot be used as forecasts. Associations do not
          establish causation.
        </p>
      </Panel>
    </div>
  );
}
function Brief({ data }: { data: Report }) {
  function download() {
    const url = URL.createObjectURL(
      new Blob([data.report.join("\n\n")], {
        type: "text/plain;charset=utf-8",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download =
      "India-" + (data.demo ? "demo-" : "") + data.cutoff.slice(0, 10) + ".txt";
    a.click();
    URL.revokeObjectURL(url);
  }
  return (
    <Panel
      title="India pre-market brief"
      icon={<Landmark />}
      action={
        <button className="more" onClick={download}>
          <Download />
          Save report
        </button>
      }
    >
      <small>{data.report[0]}</small>
      {data.report.slice(1).map((line, i) => (
        <p className="briefRow" key={i}>
          <MoveRight />
          {line}
        </p>
      ))}
    </Panel>
  );
}
export default function Global() {
  const [mode, setMode] = useState("Stored"),
    [day, chooseDay] = useState(""),
    [focus, choose] = useState("SPX"),
    [windowSize, setWindow] = useState(90);
  const params = new URLSearchParams({
    mode: mode.toLowerCase(),
    focus,
    window: String(windowSize),
  });
  if (day) params.set("day", day);
  const result = useQuery({
    queryKey: ["global", mode, day, focus, windowSize],
    queryFn: () => api<Report>("global/report?" + params),
    placeholderData: (prev, q) =>
      q?.queryKey[1] === mode && q.queryKey[2] === day
        ? keepPreviousData(prev)
        : undefined,
    retry: false,
    staleTime: 60000,
  });
  const data = result.data;
  const pick = (k: string, w: number) => {
    choose(k);
    setWindow(w);
  };
  return (
    <div className="stack globalWorkspace">
      <div className="row wrap">
        <Tabs items={["Stored", "Demo"]} value={mode} set={setMode} />
        <input
          type="date"
          aria-label="Report date"
          value={day}
          onChange={(e) => chooseDay(e.target.value)}
        />
        <button className="more" onClick={() => chooseDay("")}>
          Today
        </button>
        <button
          className="end"
          aria-label="Refresh report"
          disabled={result.isFetching}
          onClick={() => result.refetch()}
        >
          <RefreshCw className={result.isFetching ? "animate-spin" : ""} />
        </button>
      </div>
      {result.isError ? (
        <div className="panel empty" role="alert">
          {result.error.message}
          <button className="chip" onClick={() => result.refetch()}>
            Retry
          </button>
        </div>
      ) : !data ? (
        <div className="panel skeleton">Aligning publication times…</div>
      ) : (
        <>
          <div className="row wrap">
            <span className="badge">
              {data.demo ? "Simulated data" : "Stored observations"}
            </span>
            <small>
              Cutoff · {date(data.cutoff)} · {data.sessions} return sessions
              through {data.last_session ?? "—"}
            </small>
          </div>
          {!data.series.some((r) => r.value !== null) && (
            <div className="notice wrap">
              <Info />
              No releases were available at this cutoff. Import sources or
              explore an isolated example.
              <button className="more end" onClick={() => setMode("Demo")}>
                Explore demo <ArrowRight />
              </button>
            </div>
          )}
          <div className="regimes">
            {[
              [
                "Global breadth",
                fmt(data.sentiment, "%"),
                data.constituents + " foreign indices",
              ],
              [
                "NIFTY trend",
                data.regime.trend,
                fmt(data.regime.return20, "%") + " · 20 sessions",
              ],
              [
                "Realised risk",
                data.regime.volatility,
                fmt(data.regime.annualized, "%") + " annualised",
              ],
              ["Risk appetite", data.regime.risk, "Breadth signal"],
              [
                "Crisis screen",
                data.regime.crisis == null
                  ? "Unavailable"
                  : data.regime.crisis
                    ? "Crisis conditions"
                    : "Not triggered",
                fmt(data.regime.drawdown, "%") + " from peak",
              ],
            ].map(([title, value, detail]) => (
              <div className="panel" key={title}>
                <small>{title}</small>
                <strong>{value}</strong>
                <small>{detail}</small>
              </div>
            ))}
          </div>
          <div className="globalSplit">
            <World data={data} choose={choose} />
            <Brief data={data} />
          </div>
          <Relationships data={data} pick={pick} />
          <div className="grid3">
            {[
              "Currencies",
              "Bonds",
              "Commodities",
              "Volatility",
              "Policy",
              "Flows",
              "Liquidity",
              "Macro",
              "Equities",
            ].map((group) => (
              <Panel
                key={group}
                title={group === "Flows" ? "Institutional flows" : group}
              >
                {data.series
                  .filter((s) => s.group === group)
                  .map((s) => (
                    <button
                      className="quote globalQuote"
                      key={s.key}
                      onClick={() => {
                        choose(s.key);
                        document
                          .querySelector(".atlas")
                          ?.scrollIntoView({ block: "center" });
                      }}
                    >
                      <b>{s.name}</b>
                      <span>{fmt(s.value)}</span>
                      {change(s)}
                      <small>
                        {s.value === null
                          ? "No observations"
                          : s.unit + " · " + s.source + " · " + s.status}
                      </small>
                    </button>
                  ))}
              </Panel>
            ))}
          </div>
          <Panel title="Macroeconomic calendar" icon={<CalendarDays />}>
            <p>
              Known announcements for the next 30 days and latest releases.
              Retrieval dates are upper bounds when original timestamps are
              missing.
            </p>
            {!data.calendar.length && (
              <Empty>No releases or announced dates loaded.</Empty>
            )}
            {data.calendar.map((event, i) => (
              <div className="quote wrap" key={i}>
                <b>
                  {event.key} ·{" "}
                  {event.scheduled
                    ? "Scheduled"
                    : event.revision
                      ? "Revision"
                      : "Released"}
                </b>
                <small>
                  {event.source}
                  {event.period ? " · " + event.period.slice(0, 10) : ""}
                </small>
                <span>{fmt(event.value)}</span>
                <small>
                  {event.timing === "retrieved"
                    ? "Retrieved "
                    : event.timing === "vintage-day"
                      ? "Vintage bound "
                      : ""}
                  {date(event.time)}
                </small>
              </div>
            ))}
          </Panel>
        </>
      )}
    </div>
  );
}
