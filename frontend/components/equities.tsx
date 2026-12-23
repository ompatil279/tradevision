"use client";
import Link from "next/link";
import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  BookOpen,
  Star,
  ChartCandlestick,
  Plus,
  RotateCcw,
} from "lucide-react";
import { api } from "@/lib/api";
import { Panel, Empty, Tabs, num } from "./common";
import "./equities.css";

type Values = Record<string, number | null>;
type Check = {
  key: string;
  operator: string;
  threshold: number | null;
  value: number | null;
  passed: boolean | null;
};
type Stock = {
  id: number;
  name: string;
  symbol: string;
  exchange: string;
  sector: string;
  type: string;
  scope: string;
  fy: string | null;
  quarter: string | null;
  ownership: string | null;
  stale: boolean;
  quote: null | { date: string; source: string; basis: string };
  metrics: Values;
  screens: string[];
  peer_medians: Values;
  assessments: { label: string; checks: Check[]; passed: boolean | null }[];
};
type Screen = {
  at: string;
  universe: number;
  count: number;
  items: Stock[];
  presets: Record<string, string>;
  metrics: string[];
  sectors: string[];
};
type Release = {
  report: string;
  period: string;
  published: string;
  available: string;
  source: string;
  url: string;
  latest: boolean;
  facts: Record<string, number | string>;
};
type Detail = {
  company: Stock;
  peers: Stock[];
  history: Release[];
  news: { title: string; url: string; source: string; at: string }[];
};
const titles: Record<string, string> = {
  revenue: "Revenue / total income",
  profit: "Net profit",
  eps: "EPS ₹",
  pe: "P/E",
  pb: "P/B",
  roe: "ROE %",
  roce: "ROCE %",
  debt_equity: "Debt / equity",
  fcf: "Free cash flow",
  operating_margin: "Operating margin %",
  revenue_growth: "Revenue YoY %",
  profit_growth: "Profit YoY %",
  dividend_yield: "Dividend yield %",
  price: "Close ₹",
  pledged: "Promoter pledged %",
  promoter: "Promoter %",
  institutional: "Institutional %",
  holding_change: "Institutional Δ pp",
  quarter_eps: "Quarter EPS ₹",
  expected_eps: "Estimate ₹",
  surprise: "EPS surprise %",
  rsi: "RSI 14",
  distance_to_high: "Gap to 20D high %",
  momentum: "20D return %",
  gnpa: "Gross NPA %",
  nnpa: "Net NPA %",
  car: "Capital adequacy %",
  nim: "NIM %",
  roa: "ROA %",
  casa: "CASA %",
  cost_income: "Cost / income %",
  cfo: "Operating cash flow",
  dps: "Dividend / share ₹",
  shares: "Shares (crore)",
  profit_qoq: "Profit QoQ %",
  revenue_qoq: "Revenue QoQ %",
  profit_yoy: "Quarter profit YoY %",
  revenue_yoy: "Quarter revenue YoY %",
};
const label = (k: string) =>
  titles[k] || k.replaceAll("_", " ").replace(/^./, (x) => x.toUpperCase());
const fmt = (v: number | null | undefined) => (v == null ? "—" : num(v));
const day = (s: string) => s.slice(0, 10);
const link = (id: number, date: string, scope: string) =>
  "/fundamental?" +
  new URLSearchParams({ asset: String(id), day: date, scope });
function Watch({ stock }: { stock: Stock }) {
  const [message, say] = useState("");
  const [busy, lock] = useState(false);
  return (
    <details className="eqWatch">
      <summary>
        <Star size={14} /> Save to private watchlist
      </summary>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const data = new FormData(form);
          lock(true);
          say("");
          let token = "";
          try {
            const auth = await api<{ access_token: string }>(
              "auth/login",
              "",
              "POST",
              { email: data.get("email"), password: data.get("password") },
            );
            token = auth.access_token;
            await api("watchlists", token, "POST", {
              name: data.get("list"),
              asset_id: stock.id,
            });
            say("Saved " + stock.symbol + " in " + data.get("list"));
            form.reset();
          } catch (e) {
            say(e instanceof Error ? e.message : "Save failed");
          } finally {
            if (token)
              await api("auth/logout", token, "POST").catch(() =>
                say("Check your saved list. Session logout failed."),
              );
            lock(false);
          }
        }}
      >
        <input
          aria-label="List name"
          name="list"
          defaultValue="Research"
          required
        />
        <input
          name="email"
          type="email"
          aria-label="Watchlist email"
          placeholder="Email"
          required
        />
        <input
          name="password"
          aria-label="Watchlist password"
          type="password"
          placeholder="Password"
          required
        />
        <button className="chip" disabled={busy}>
          Sign in and save
        </button>
        <Link className="blue" href="/settings">
          Register or manage lists
        </Link>
      </form>
      <p role="status">{message}</p>
    </details>
  );
}
function Table({
  rows,
  date,
  scope,
  columns,
}: {
  rows: Stock[];
  date: string;
  scope: string;
  columns: string[];
}) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Company</th>
            <th>FY end</th>
            {columns.map((k) => (
              <th key={k}>{label(k)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((x) => (
            <tr key={x.id}>
              <td>
                <Link className="blue" href={link(x.id, date, scope)}>
                  {x.symbol} <ArrowUpRight size={13} />
                </Link>
                <small>
                  {x.exchange} · {x.sector} · {x.scope}
                </small>
              </td>
              <td>
                {x.fy || "—"}
                {x.stale && <small className="amber">Stale / missing</small>}
              </td>
              {columns.map((k) => (
                <td key={k}>{fmt(x.metrics[k])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Statements({ history }: { history: Release[] }) {
  const [period, set] = useState("Annual");
  const [chart, plot] = useState("profit");
  const rows = history
    .filter((r) => r.latest && r.report === period.toLowerCase())
    .sort((a, b) => a.period.localeCompare(b.period));
  const fields = Array.from(new Set(rows.flatMap((r) => Object.keys(r.facts))));
  const max = Math.max(
    1,
    ...rows.map((r) => Math.abs(Number(r.facts[chart] ?? 0))),
  );
  return (
    <Panel
      title="Financial statements"
      action={
        <Tabs
          items={["Annual", "Quarter", "Ownership"]}
          value={period}
          set={set}
        />
      }
    >
      {!rows.length ? (
        <Empty>No published {period.toLowerCase()} records</Empty>
      ) : (
        <>
          {period !== "Ownership" && (
            <>
              <div className="levels">
                <small>₹ crore · EPS in ₹</small>
                <Tabs
                  items={["Revenue", "Profit", "EPS"]}
                  value={
                    chart === "profit"
                      ? "Profit"
                      : chart === "eps"
                        ? "EPS"
                        : "Revenue"
                  }
                  set={(v) => plot(v.toLowerCase())}
                />
              </div>
              <div className="eqChart">
                {rows.map((r) => (
                  <div key={r.period}>
                    <small>{r.period}</small>
                    <div>
                      <div
                        style={{
                          width:
                            (Math.abs(Number(r.facts[chart] ?? 0)) * 100) /
                              max +
                            "%",
                          background:
                            Number(r.facts[chart]) < 0
                              ? "var(--red)"
                              : "var(--blue)",
                        }}
                      />
                    </div>
                    <b>{fmt(r.facts[chart] as number)}</b>
                  </div>
                ))}
              </div>
            </>
          )}
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Reported figures</th>
                  {rows.map((r) => (
                    <th key={r.period}>
                      <a
                        className="blue"
                        href={r.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {r.period} ↗
                      </a>
                      <small>
                        Available{" "}
                        {new Date(r.available).toLocaleDateString("en-GB", {
                          timeZone: "Asia/Kolkata",
                        })}{" "}
                        IST
                      </small>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {fields.map((k) => (
                  <tr key={k}>
                    <td>{label(k)}</td>
                    {rows.map((r) => (
                      <td key={r.period}>{fmt(r.facts[k] as number)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Panel>
  );
}
function Profile({
  d,
  date,
  scope,
}: {
  d: Detail;
  date: string;
  scope: string;
}) {
  const x = d.company;
  const updates = d.history.filter((r) =>
    ["guidance", "rating"].includes(r.report),
  );
  const lender = x.type !== "corporate";
  const keys = [
    "profit",
    "revenue",
    "eps",
    "profit_growth",
    "revenue_growth",
    "roe",
    "pe",
    "pb",
    "dividend_yield",
    ...(lender
      ? ["nim", "car", "roa", "gnpa", "nnpa", "casa", "cost_income", "loans"]
      : ["operating_margin", "roce", "debt_equity", "fcf"]),
    "quarter_eps",
    "revenue_qoq",
    "profit_qoq",
    "revenue_yoy",
    "profit_yoy",
    "expected_eps",
    "surprise",
    "promoter",
    "pledged",
    "institutional",
    "holding_change",
    "rsi",
    "momentum",
    "distance_to_high",
  ];
  return (
    <>
      <Panel
        title={x.name + " · " + x.symbol}
        action={
          <Link
            className="blue"
            href={
              "/data?" +
              new URLSearchParams({
                asset: String(x.id),
                symbol: x.symbol,
                source: x.quote?.source ?? "",
                day: date,
              })
            }
          >
            <ChartCandlestick size={15} /> Technical analysis
          </Link>
        }
      >
        <div className="levels">
          <span>
            {x.exchange} · {x.sector} · {x.type.toUpperCase()} · {x.scope}
          </span>
          <b>
            {x.metrics.price != null
              ? "₹" + fmt(x.metrics.price)
              : "No fresh close"}
          </b>
        </div>
        <small>
          FY {x.fy || "—"} {x.stale ? "· Stale or missing" : ""} · Quarter{" "}
          {x.quarter || "—"} · Holdings {x.ownership || "—"}{" "}
          {x.quote &&
            " · " +
              x.quote.source +
              " " +
              day(x.quote.date) +
              " · " +
              x.quote.basis +
              " signals"}
        </small>
        <div className="row wrap">
          {x.screens.map((s) => (
            <span key={s} className="chip">
              {s}
            </span>
          ))}
        </div>
        <Watch key={x.id} stock={x} />
      </Panel>
      <Statements history={d.history} />
      <div className="eqPair">
        <Panel title="Key ratios and metrics">
          <div className="eqMetrics">
            {keys.map((k) => (
              <div key={k}>
                <small>{label(k)}</small>
                <strong>{fmt(x.metrics[k])}</strong>
              </div>
            ))}
          </div>
        </Panel>
        <Panel title="Assessment rules">
          <small>Reported periods · Peer thresholds exclude this company</small>
          {x.assessments.map((a) => (
            <div className="eqRule" key={a.label}>
              <div className="levels">
                <b>{a.label}</b>
                <span
                  className={
                    a.passed == null ? "muted" : a.passed ? "up" : "amber"
                  }
                >
                  {a.passed == null
                    ? "Insufficient data"
                    : a.passed
                      ? "Meets"
                      : "Below rule"}
                </span>
              </div>
              {a.checks.map((c) => (
                <small key={c.key}>
                  {label(c.key)} · {fmt(c.value)} {c.operator}{" "}
                  {fmt(c.threshold)}
                </small>
              ))}
            </div>
          ))}
        </Panel>
      </div>
      <Panel title={"Sector peers · " + d.peers.length}>
        {d.peers.length ? (
          <Table
            rows={[x, ...d.peers]}
            date={date}
            scope={scope}
            columns={["revenue_growth", "profit_growth", "roe", "pe", "pb"]}
          />
        ) : (
          <Empty>No peer with matching sector, type, year and scope</Empty>
        )}
      </Panel>
      <div className="eqPair">
        <Panel title="Guidance and credit changes">
          {updates.length ? (
            updates.map((r) => (
              <div className="eqRule" key={r.available + r.report}>
                <a
                  href={r.url}
                  target="_blank"
                  rel="noreferrer"
                  className="blue"
                >
                  {r.source} ↗
                </a>
                <p>
                  {r.facts.guidance ||
                    [
                      r.facts.agency,
                      r.facts.previous_rating,
                      "→",
                      r.facts.rating,
                    ].join(" ")}
                </p>
              </div>
            ))
          ) : (
            <Empty>No published updates</Empty>
          )}
        </Panel>
        <Panel title="Company news" link="news">
          {d.news.length ? (
            d.news.map((n, i) => (
              <div key={i} className="eqRule">
                <small>
                  {day(n.at)} · {n.source}
                </small>
                <a href={n.url} target="_blank" rel="noreferrer">
                  {n.title} ↗
                </a>
              </div>
            ))
          ) : (
            <Empty>No matched stored reports</Empty>
          )}
        </Panel>
      </div>
      <Panel title="Filing history">
        <details>
          <summary>
            {d.history.length} records · Sources and revision times
          </summary>
          {d.history.map((r, i) => (
            <div className="eqRule" key={i}>
              <a className="blue" href={r.url} target="_blank" rel="noreferrer">
                {r.report} · {r.period} · {r.source} ↗
              </a>
              <small>
                {r.latest ? "Current" : "Superseded"} · Publication{" "}
                {r.published} · Available {r.available}
              </small>
            </div>
          ))}
        </details>
      </Panel>
    </>
  );
}
function Desk({ page }: { page: string }) {
  const url = useSearchParams();
  const [date, setDate] = useState(url.get("day") || "");
  const [scope, setScope] = useState(url.get("scope") || "preferred");
  const [search, find] = useState("");
  const [sector, group] = useState("");
  const [preset, pick] = useState("");
  const [sort, order] = useState("symbol");
  const [rules, filter] = useState<string[]>([]);
  const [offset, move] = useState(0);
  const [desc, reverse] = useState(false);
  const profile = page === "fundamental";
  const reset = () => {
    move(0);
    filter([]);
    order("symbol");
    reverse(false);
    find("");
    group("");
    pick("");
  };
  const { data: today } = useQuery({
    queryKey: ["ist-date"],
    queryFn: () => new Date(Date.now() + 19800000).toISOString().slice(0, 10),
    refetchInterval: 60000,
  });
  const base = new URLSearchParams({ scope });
  if (date && date !== today) base.set("as_of", date + "T23:59:59.999+05:30");
  const params = new URLSearchParams(base);
  for (const [k, v] of Object.entries({
    sector,
    q: search,
    preset,
    sort,
    descending: String(desc),
    offset: String(offset),
  }))
    params.set(k, v);
  rules.forEach((r) => params.append("rule", r));
  const query = useQuery({
    queryKey: ["equities", params.toString()],
    queryFn: () => api<Screen>("equities/screen?" + params),
    enabled: !!today,
    retry: false,
  });
  const data = query.data;
  const id = profile
    ? Number(url.get("asset")) || data?.items[0]?.id
    : undefined;
  const detail = useQuery({
    queryKey: ["issuer", id, base.toString()],
    queryFn: () => api<Detail>("equities/" + id + "?" + base),
    enabled: !!id && !!today,
    retry: false,
  });
  const columns = Array.from(
    new Set([
      ...(sort === "symbol" ? [] : [sort]),
      ...rules.map((r) => r.split(":")[0]),
      "eps",
      "revenue_growth",
      "profit_growth",
      "roe",
      "pe",
      "pb",
      "debt_equity",
      "rsi",
    ]),
  );
  return (
    <div className="equityDesk stack">
      <div className="levels">
        <div className="row wrap">
          <BookOpen size={16} />
          Published results · IST
          <input
            aria-label="Filing cutoff"
            type="date"
            value={date}
            max={today}
            onChange={(e) => {
              setDate(e.target.value);
              move(0);
            }}
          />
          <button className="blue" onClick={() => setDate("")}>
            Latest
          </button>
          <select
            aria-label="Reporting scope"
            value={scope}
            onChange={(e) => {
              setScope(e.target.value);
              move(0);
            }}
          >
            <option value="preferred">Consolidated first</option>
            <option value="consolidated">Consolidated</option>
            <option value="standalone">Standalone</option>
          </select>
        </div>
        <Link
          className="blue"
          href={
            (profile ? "/screener" : "/fundamental") +
            "?" +
            new URLSearchParams({ day: date, scope })
          }
        >
          {profile ? "Stock screener" : "Company research"} ↗
        </Link>
      </div>
      <Panel
        title={profile ? "Find a company" : "Screen Indian equities"}
        action={
          <button onClick={reset}>
            <RotateCcw size={14} />
            Reset filters
          </button>
        }
      >
        <div className="row wrap">
          <input
            type="search"
            placeholder="Company or symbol"
            aria-label="Find company"
            value={search}
            onChange={(e) => {
              find(e.target.value);
              move(0);
            }}
          />
          {!profile && (
            <>
              <select
                aria-label="Predefined screen"
                value={preset}
                onChange={(e) => {
                  pick(e.target.value);
                  move(0);
                }}
              >
                <option value="">All screens</option>
                {Array.from(
                  new Set([preset, ...Object.keys(data?.presets ?? {})]),
                )
                  .filter(Boolean)
                  .map((k) => (
                    <option key={k}>{k}</option>
                  ))}
              </select>
              <select
                aria-label="Company sector"
                value={sector}
                onChange={(e) => {
                  group(e.target.value);
                  move(0);
                }}
              >
                <option value="">All sectors</option>
                {Array.from(new Set([sector, ...(data?.sectors ?? [])]))
                  .filter(Boolean)
                  .map((k) => (
                    <option key={k}>{k}</option>
                  ))}
              </select>
            </>
          )}
        </div>
        {data && (
          <>
            {!profile && (
              <>
                <p>
                  {data.presets[preset] ||
                    "Combine numeric conditions. Missing values cannot satisfy a filter."}
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    filter([
                      ...rules,
                      [f.get("metric"), f.get("op"), f.get("value")].join(":"),
                    ]);
                    move(0);
                  }}
                >
                  <select aria-label="Filter metric" name="metric">
                    {data.metrics.map((k) => (
                      <option key={k} value={k}>
                        {label(k)}
                      </option>
                    ))}
                  </select>
                  <select aria-label="Comparison" name="op">
                    <option value="min">≥</option>
                    <option value="max">≤</option>
                  </select>
                  <input
                    name="value"
                    aria-label="Filter threshold"
                    placeholder="Value"
                    type="number"
                    step="any"
                    required
                  />
                  <button className="chip">
                    <Plus size={14} />
                    Add filter
                  </button>
                </form>
                <div className="row wrap">
                  {rules.map((r, i) => {
                    const [k, o, n] = r.split(":");
                    return (
                      <button
                        key={i}
                        className="chip"
                        onClick={() => {
                          filter(rules.filter((_, j) => i !== j));
                          move(0);
                        }}
                      >
                        {label(k)} {o === "min" ? "≥" : "≤"} {n} ×
                      </button>
                    );
                  })}
                </div>
              </>
            )}
            <div className="levels">
              <span>
                {data.count} of {data.universe} listings
              </span>
              {!profile && (
                <div className="row wrap">
                  <select
                    aria-label="Sort companies"
                    value={sort}
                    onChange={(e) => {
                      order(e.target.value);
                      move(0);
                    }}
                  >
                    <option value="symbol">Symbol</option>
                    {data.metrics.map((k) => (
                      <option key={k} value={k}>
                        {label(k)}
                      </option>
                    ))}
                  </select>
                  <button
                    aria-label="Reverse sort"
                    onClick={() => reverse(!desc)}
                  >
                    {desc ? "Descending" : "Ascending"}
                  </button>
                </div>
              )}
            </div>
            {profile && (
              <div className="row wrap">
                {data.items.map((x) => (
                  <Link
                    className={x.id === id ? "chip blue" : "chip"}
                    key={x.id}
                    href={link(x.id, date, scope)}
                  >
                    {x.symbol} · {x.exchange}
                  </Link>
                ))}
              </div>
            )}
          </>
        )}
      </Panel>
      {query.isError ? (
        <Panel title="Unavailable">
          <p role="alert">{query.error.message}</p>
          <button onClick={() => query.refetch()}>Retry</button>
        </Panel>
      ) : !data ? (
        <Panel title="Loading disclosures…">
          <span role="status">Reading published data…</span>
        </Panel>
      ) : (
        <>
          {!data.universe ? (
            <Panel title="No published results">
              <p>Import verified releases or choose a later cutoff.</p>
              <code>
                docker compose exec backend python -m backend.disclosures
              </code>
              <button className="blue" onClick={() => query.refetch()}>
                Refresh
              </button>
            </Panel>
          ) : (
            <>
              {!data.count && (
                <Panel title="No matches">
                  <Empty>Change your conditions or reporting scope.</Empty>
                </Panel>
              )}
              {!profile && !!data.count && (
                <Panel title="Matching companies">
                  <Table
                    rows={data.items}
                    columns={columns}
                    date={date}
                    scope={scope}
                  />
                </Panel>
              )}
              {data.count > 50 && (
                <div className="levels">
                  <button disabled={!offset} onClick={() => move(offset - 50)}>
                    Previous
                  </button>
                  {offset + 1}–{offset + data.items.length}
                  <button
                    disabled={offset + 50 >= data.count}
                    onClick={() => move(offset + 50)}
                  >
                    Next
                  </button>
                </div>
              )}
              {profile &&
                id &&
                (detail.isError ? (
                  <Panel title="Company unavailable">
                    {detail.error.message}
                  </Panel>
                ) : detail.data ? (
                  <Profile key={id} d={detail.data} date={date} scope={scope} />
                ) : (
                  <Panel title="Loading company…">
                    <span role="status">Reading published data…</span>
                  </Panel>
                ))}
            </>
          )}
          <small>
            ₹ crore unless per share or percentage · — unavailable · Rule
            matches are research filters. Coverage depends on imported
            statements and prices.
          </small>
        </>
      )}
    </div>
  );
}
export default function Equities({ page }: { page: string }) {
  return (
    <Suspense>
      <Desk page={page} />
    </Suspense>
  );
}
