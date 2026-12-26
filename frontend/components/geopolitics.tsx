"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Globe2,
  ShieldAlert,
  ArrowUpRight,
  RefreshCw,
  Layers,
} from "lucide-react";
import { api } from "@/lib/api";
import { Panel, Tabs, Empty, Select, tone } from "./common";
import { eventReview, exposureCounts, type ExposureKind } from "@/lib/geo-review";
import "./geo.css";

type EventData = {
  id: number;
  title: string;
  source: string;
  at: string;
  published: string;
  available: string;
  url: string;
  origin: string;
  category: string;
  phase: string;
  severity: number;
  countries: string[];
  disputed: boolean;
  reliability: number;
  duration: string;
  channel: string;
  quote: string | null;
  companies: string[];
  stocks: string[];
  commodities: string[];
  sectors: string[];
  expectation: { url: string; text: string; available_at: string } | null;
};
type Overview = {
  index: number | null;
  as_of: string;
  events: EventData[];
  alerts: number[];
  timeline: { score: number | null; at: string; events: number }[];
  countries: {
    name: string;
    position: number[] | null;
    score: number;
    count: number;
  }[];
};
type Stats = {
  n: number;
  median: number | null;
  iqr: number | null;
  ci: number[] | null;
};
type Outcome = {
  id: number;
  start: string;
  end: string;
  raw: number;
  benchmark: number | null;
  excess: number | null;
};
type Study = {
  event: EventData;
  eligible: number;
  matches: (EventData & {
    similarity: number;
    cosine: number;
    excluded: string | null;
  })[];
  matrix: {
    asset: string;
    source: string | null;
    actual_source: string | null;
    actual_benchmark: string | null;
    benchmark: string;
    benchmark_source: string | null;
    cells: Record<
      number,
      {
        raw: Stats;
        excess: Stats;
        results: Outcome[];
        overlap: number;
        observed: Outcome | null;
      }
    >;
  }[];
  findings: string[];
  explanation: string;
};
const stamp = (s: string) =>
  new Date(s).toLocaleString("en-GB", {
    timeZone: "UTC",
    dateStyle: "medium",
    timeStyle: "short",
  }) + " UTC";
const fmt = (n: number | null | undefined, unit = "") =>
  n == null ? "—" : n.toFixed(2) + unit;
const link = (url: string, name: string) => (
  <a
    className="more"
    href={url}
    target="_blank"
    rel="noopener noreferrer nofollow"
  >
    {name}
    <ArrowUpRight size={13} />
  </a>
);
function useRisk(day = "") {
  return useQuery({
    queryKey: ["geo", day],
    queryFn: () =>
      api<Overview>(
        "geo/overview" + (day ? "?as_of=" + day + "T23:59:59Z" : ""),
      ),
    refetchInterval: day ? false : 60000,
    retry: 1,
  });
}
export function GeoPreview() {
  const { data, isError } = useRisk();
  if (!data)
    return (
      <small>
        {isError
          ? "Geopolitical service unavailable"
          : "Checking stored events…"}
      </small>
    );
  return (
    <>
      <div className="row wrap">
        <b>{fmt(data.index)} / 100</b>
        <small>
          {data.events.length} stored events · {data.alerts.length} alerts
        </small>
      </div>
      {data.events.slice(0, 3).map((e) => (
        <details key={e.id}>
          <summary>
            <small>
              {e.category} · {e.phase}
            </small>
            {e.title}
          </summary>
          {link(e.url, e.source)}
        </details>
      ))}
      {!data.events.length && (
        <small>Start the geo worker to collect events.</small>
      )}
    </>
  );
}
function Matrix({ data }: { data: Study }) {
  const [mode, setMode] = useState("Returns"),
    [selection, select] = useState([0, 7]);
  const [index, h] = selection,
    row = data.matrix[index],
    cell = row.cells[h];
  const stat = mode === "Excess" ? "excess" : "raw",
    actual = mode === "Realised",
    unit = stat === "raw" ? "%" : " pp";
  const reports = actual
    ? cell.observed
      ? [cell.observed]
      : []
    : cell.results;
  return (
    <Panel
      title="Asset impact matrix"
      icon={<Layers />}
      action={
        <Tabs
          items={["Returns", "Excess", "Realised"]}
          value={mode}
          set={setMode}
        />
      }
    >
      <small>
        {actual
          ? "Selected event only · subsequent price return"
          : "Historical comparisons · median " +
            (stat === "raw" ? "price return" : "excess over benchmark") +
            " · n per window"}
      </small>
      <div className="studyScroll">
        <table className="studyTable">
          <thead>
            <tr>
              <th>Trading sessions</th>
              {[1, 3, 7, 30, 90].map((n) => (
                <th key={n}>{n}D</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.matrix.map((r, i) => (
              <tr key={r.asset}>
                <th>{r.asset}</th>
                {[1, 3, 7, 30, 90].map((n) => {
                  const c = r.cells[n],
                    v = actual ? c.observed?.raw : c[stat].median;
                  return (
                    <td key={n}>
                      <button
                        aria-pressed={i === index && n === h}
                        aria-label={r.asset + " " + n + " sessions"}
                        onClick={() => select([i, n])}
                        className={tone(v ?? 0)}
                      >
                        {fmt(v, unit)}
                        {!actual && <small>n {c[stat].n}</small>}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row wrap">
        <b>
          {row.asset} · {h} sessions
        </b>
        <small>
          {(actual ? row.actual_source : row.source) ?? "No eligible series"}
        </small>
      </div>
      <p>
        Benchmark · {row.benchmark}{" "}
        {(actual ? row.actual_benchmark : row.benchmark_source) &&
          " · " + (actual ? row.actual_benchmark : row.benchmark_source)}
      </p>
      {!actual && (
        <>
          <div className="row wrap">
            <span>Median {fmt(cell[stat].median, unit)}</span>
            <span>IQR {fmt(cell[stat].iqr, unit)}</span>
            <span>
              95% interval{" "}
              {cell[stat].ci?.map((n) => fmt(n, unit)).join(" to ") ??
                "unavailable"}
            </span>
          </div>
          <small>
            {cell.overlap} overlapping windows excluded.{" "}
            {cell[stat].n < 5
              ? "Insufficient evidence for an interval."
              : "Bootstrap interval for the median."}
          </small>
        </>
      )}
      {reports.length > 0 && (
        <details>
          <summary>Inspect matched closes and benchmarks</summary>
          {reports.map((r) => (
            <p key={r.id}>
              #{r.id} · {stamp(r.start)} → {stamp(r.end)} · Return{" "}
              {fmt(r.raw, "%")} · Benchmark {fmt(r.benchmark, "%")} · Excess{" "}
              {fmt(r.excess, " pp")}
            </p>
          ))}
        </details>
      )}
      <p>
        A dash means no usable observation. Close-to-close moves may include
        trading before the news. Historical associations cannot establish cause.
      </p>
    </Panel>
  );
}
function Investigation({ event: e, cut }: { event: EventData; cut: string }) {
  const r = useQuery({
    queryKey: ["geo-study", e.id, cut],
    queryFn: () =>
      api<Study>("geo/events/" + e.id + "?as_of=" + encodeURIComponent(cut)),
    retry: 1,
  });
  const d = r.data;
  const prior = d?.event.expectation ?? e.expectation;
  return (
    <div className="stack">
      <Panel title="Event assessment" action={link(e.url, e.source)}>
        <div className="row wrap">
          <span className="badge">{e.category}</span>
          <b>{e.phase}</b>
          <small>
            Severity {e.severity}/5 · Evidence weight {fmt(e.reliability)}
          </small>
        </div>
        <h3>{e.title}</h3>
        {e.disputed && (
          <p className="amber">
            Conflicting reporting flagged at ingestion. Check the source before
            interpreting this event.
          </p>
        )}
        <small>
          {e.countries.join(", ") || "Location unresolved"} ·{" "}
          {e.origin === "register"
            ? "Publication day bound"
            : e.origin === "news"
              ? "News timestamp"
              : "Event time"}{" "}
          · {stamp(e.at)}
        </small>
        {e.quote && (
          <blockquote>
            <small>MiniLM evidence extract · </small>
            {e.quote}
          </blockquote>
        )}
        <p>
          <b>Possible transmission</b> · {e.channel}
        </p>
        <p>
          Review horizon · {e.duration}
          <br />
          Sectors · {e.sectors.join(", ")}
          <br />
          Stocks to check · {e.stocks.join(", ")}
          <br />
          Commodities · {e.commodities.join(", ") || "No direct screen"}
        </p>
        <small>
          Scenario watchlist only. Named companies ·{" "}
          {e.companies.join(", ") || "None identified"}
        </small>
        <p>
          Prior expectations ·{" "}
          {prior ? (
            <>
              {prior.text} {link(prior.url, stamp(prior.available_at))}
            </>
          ) : (
            "No dated pre-event evidence"
          )}
        </p>
        <small>
          {e.origin === "usgs" ? "Updated" : "Published"} {stamp(e.published)} ·
          Available {stamp(e.available)}
        </small>
      </Panel>
      {!d ? (
        <div className="panel">
          {r.isError
            ? "Historical comparison unavailable"
            : "Matching historical events…"}{" "}
          {r.isError && <button onClick={() => r.refetch()}>Retry</button>}
        </div>
      ) : (
        <>
          <Panel
            title="Historical comparison"
            action={
              <small>
                {d.eligible} eligible · {d.matches.length} matches
              </small>
            }
          >
            <small>
              MiniLM similarity and event features · previous evidence only
            </small>
            <p>{d.explanation}</p>
            <p>
              {d.findings.join(" ") ||
                "Insufficient evidence for a directional conclusion from seven-session benchmark comparisons."}
            </p>
            <div className="matches">
              {d.matches.map((x) => (
                <details key={x.id}>
                  <summary>
                    <small>
                      #{x.id} · {x.at.slice(0, 10)} ·{" "}
                      {fmt(x.similarity * 100, "%")} similarity ·{" "}
                      {x.excluded ?? "Eligible"}
                    </small>
                    {x.title}
                  </summary>
                  <p>
                    {x.countries.join(", ")} · {x.category} · {x.phase} ·
                    Severity {x.severity}/5 · Cosine {fmt(x.cosine)}
                  </p>
                  {link(x.url, x.source)}
                </details>
              ))}
            </div>
            {!d.matches.length && (
              <small>No previous event cleared the similarity threshold.</small>
            )}
          </Panel>
          <Matrix data={d} />
        </>
      )}
    </div>
  );
}
export default function Geopolitics() {
  const [yesterday] = useState(() =>
    new Date(Date.now() - 86400000).toISOString().slice(0, 10),
  );
  const [day, date] = useState(""),
    [country, locate] = useState(""),
    [category, group] = useState("All categories"),
    [selected, pick] = useState(0),
    [point, hover] = useState(29),
    [kind, setKind] = useState<ExposureKind>("sectors"),
    [tag, setTag] = useState(""),
    [query, search] = useState(""),
    [floor, minimum] = useState(1),
    [contested, disputes] = useState(false),
    [order, sort] = useState("Latest"),
    [alerts, flag] = useState(false);
  const result = useRisk(day),
    data = result.data;
  function filter(name: string) {
    locate(name);
    setTag("");
    search("");
    minimum(1);
    disputes(false);
    sort("Latest");
    group("All categories");
    flag(false);
    pick(0);
  }
  const matches = eventReview(
    data?.events.filter(
      (e) =>
        (!country || e.countries.includes(country)) &&
        (category === "All categories" || e.category === category) &&
        (!alerts || data.alerts.includes(e.id)),
    ) ?? [], query, floor, contested, order,
  );
  const counts = exposureCounts(matches,kind);
  const list = tag ? matches.filter(e => e[kind].includes(tag)) : matches;
  const event = list.find((x) => x.id === selected) ?? list[0];
  const focus = data?.timeline[point];
  return (
    <div className="stack geoDesk">
      <div className="row wrap">
        <span className="badge">Stored evidence</span>
        <input
          type="date"
          aria-label="Risk date"
          max={yesterday}
          value={day}
          onChange={(e) => {
            filter("");
            date(e.target.value);
          }}
        />
        <button
          className="more"
          onClick={() => {
            filter("");
            date("");
          }}
        >
          Latest
        </button>
        <small>{data && stamp(data.as_of)}</small>
        <button
          className="end"
          aria-label="Refresh geopolitical risk"
          onClick={() => result.refetch()}
        >
          <RefreshCw size={16} />
        </button>
      </div>
      {result.isError && (
        <div className="panel" role="alert">
          Risk data unavailable. Check the API or select an earlier date.
        </div>
      )}
      {!data && !result.isError && (
        <div className="panel skeleton">Loading events…</div>
      )}
      {data && focus && (
        <>
          <div className="geoPair">
            <Panel
              title="Global risk timeline"
              icon={<Activity />}
              action={
                <strong className="riskTotal">
                  {fmt(data.index)} <small>/ 100</small>
                </strong>
              }
            >
              <div className="riskBars" onMouseLeave={() => hover(29)}>
                {data.timeline.map((p, i) => (
                  <button
                    key={i}
                    aria-pressed={point === i}
                    aria-label={"Risk " + p.at.slice(0, 10)}
                    onMouseEnter={() => hover(i)}
                    onFocus={() => hover(i)}
                    onClick={() => hover(i)}
                  >
                    <i
                      style={{
                        height:
                          p.score === null ? 0 : Math.max(2, p.score) + "%",
                      }}
                    />
                  </button>
                ))}
              </div>
              <div className="row wrap">
                <b>{focus.at.slice(0, 10)}</b>
                <span>Index {fmt(focus.score)}</span>
                <small>{focus.events} events · 30-day lookback</small>
              </div>
              <p>
                {new Set(data.events.map((e) => e.source)).size} sources ·{" "}
                {data.countries.length} countries · {data.events.length} events
              </p>
              <small>
                Coverage depends on stored sources. No observations means no
                score.
              </small>
              <details>
                <summary>Index methodology</summary>
                <p>
                  Severity ÷ 5 × evidence weight × phase multiplier × seven-day
                  half-life decay. Escalation weighs 1.3, easing 0.55 and
                  unclear 1. Keep the strongest event per category, country set
                  and UTC day. For each category total S, add S / (1 + S / 2) to
                  T. Index = 100 × (1 − exp(−T / 5)). Missing coverage stays
                  blank. This is a monitoring score, not a probability.
                </p>
              </details>
            </Panel>
            <Panel
              title="Country risk"
              icon={<Globe2 />}
              action={
                <button className="more" onClick={() => locate("")}>
                  All countries
                </button>
              }
            >
              <div className="geo-scroll">
                <div className="atlas riskAtlas">
                  {data.countries.map(
                    (c) =>
                      c.position && (
                        <button
                          key={c.name}
                          title={c.name + " · " + fmt(c.score)}
                          aria-label={"Inspect " + c.name}
                          aria-pressed={country === c.name}
                          onClick={() => { locate(c.name); pick(0); }}
                          style={{
                            left: (180 + c.position[1]) / 3.6 + "%",
                            top:
                              (((90 - c.position[0]) * 1000) / 360 - 12) / 4 +
                              "%",
                            background:
                              c.score >= 40
                                ? "var(--red)"
                                : c.score >= 15
                                  ? "var(--amber)"
                                  : "var(--blue)",
                          }}
                        />
                      ),
                  )}
                </div>
              </div>
              <div className="countryList">
                {data.countries.map((c) => (
                  <button
                    className="chip"
                    key={c.name}
                    aria-pressed={country === c.name}
                    onClick={() => { locate(c.name); pick(0); }}
                  >
                    {c.name} <b>{fmt(c.score)}</b> <small>· {c.count}</small>
                  </button>
                ))}
              </div>
            </Panel>
          </div>
          {!data.events.length ? (
            <Panel title="No events in this window">
              <p>Use a date with imported evidence or start the collector.</p>
              <code>docker compose --profile geo up -d --build</code>
            </Panel>
          ) : (
            <>
              <div className="geoFilters">
                <label>Search events and exposures
                  <input type="search" placeholder="Stock, sector, country or keyword"
                    value={query} onChange={e => { search(e.target.value); pick(0); }} />
                </label>
                <label>Minimum severity
                  <select value={floor} onChange={e => { minimum(Number(e.target.value)); pick(0); }}>
                    {[1,2,3,4,5].map(n => <option value={n} key={n}>{n === 1 ? "All levels" : n + " / 5 and above"}</option>)}
                  </select>
                </label>
                <label>Order by
                  <Select label="Order events" value={order} items={["Latest","Severity"]}
                    onChange={value => { sort(value); pick(0); }} />
                </label>
              </div>
              <div className="row wrap">
                <Select
                  label="Event category"
                  items={[
                    "All categories",
                    ...new Set(data.events.map((e) => e.category)),
                  ]}
                  value={category}
                  onChange={group}
                />
                <button
                  className="chip alertFilter"
                  aria-pressed={alerts}
                  onClick={() => {
                    pick(0);
                    flag(!alerts);
                  }}
                >
                  <ShieldAlert size={15} /> Escalation alerts ·{" "}
                  {data.alerts.length} total
                </button>
                <button className="chip alertFilter" aria-pressed={contested}
                  onClick={() => { disputes(!contested); pick(0); }}>
                  Disputed only
                </button>
                <button className="more" onClick={() => filter("")}>
                  Clear filters
                </button>
                <small role="status">
                  {country || "Global"} · {list.length} events
                </small>
              </div>
              <Panel title="Potential exposures" action={<small>{matches.length} matching events before tag selection</small>}>
                <div className="row wrap">
                  {(["sectors","stocks","commodities"] as const).map(key => (
                    <button key={key} className="chip" aria-pressed={key === kind}
                      onClick={() => { setKind(key); setTag(""); pick(0); }}>
                      {key.charAt(0).toUpperCase() + key.slice(1)}
                    </button>
                  ))}
                  {tag && <button className="more" onClick={() => setTag("")}>Clear tag · {tag}</button>}
                </div>
                <div className="eventExposure">
                  {counts.map(([label, count]) => (
                    <button key={label} aria-pressed={label === tag}
                      onClick={() => { setTag(label === tag ? "" : label); pick(0); }}>
                      <span>{label}</span><b>{count}</b>
                      <i aria-hidden="true" style={{width: count / matches.length * 100 + "%"}} />
                    </button>
                  ))}
                </div>
                <small>{counts.length ? "Select a tag to narrow the event monitor. Each bar shows the share of matching events carrying that tag. Tags can overlap and do not indicate price direction." : "No exposure tags in this group."}</small>
              </Panel>
              <div className="geoBody">
                <Panel
                  title={alerts ? "Escalations · 72 hours" : "Event monitor"}
                >
                  <div className="geoEvents">
                    {list.map((e) => (
                      <button
                        key={e.id}
                        aria-pressed={event?.id === e.id}
                        onClick={() => pick(e.id)}
                      >
                        <small>
                          {e.at.slice(0, 10)} · {e.source} · {e.severity}/5
                          {e.disputed && <b className="amber"> · Disputed</b>}
                        </small>
                        {e.title}
                      </button>
                    ))}
                    {!list.length && <Empty>No matching events.</Empty>}
                  </div>
                </Panel>
                {event && (
                  <Investigation
                    key={event.id}
                    event={event}
                    cut={data.as_of}
                  />
                )}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
