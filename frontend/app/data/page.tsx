"use client";
import dynamic from "next/dynamic";
import type { Metrics, Comparison } from "@/components/studies";
import Link from "next/link";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  useQuery,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { api, type Collection } from "@/lib/api";
import { Panel, Empty, Select, num } from "@/components/common";
import { ArrowLeft } from "lucide-react";

const Studies = dynamic(() => import("@/components/studies"), { ssr: false });
type Coverage = {
  asset_id: number;
  symbol: string;
  code: string;
  source: string;
  mode: string;
  count: number;
  first: string;
  last: string;
  timeframe: string;
};
type Source = {
  name: string;
  configured: boolean;
  key_required: boolean;
  last_ingestion: string | null;
};
type Rate = {
  id: number;
  series: string;
  source: string;
  value: string;
  unit: string;
  observed_at: string;
  available_at: string;
};
export type Bar = {
  observed_at: string;
  available_at: string;
  published_at: string;
  ingested_at: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
};
type Series = {
  analysis: Metrics | null;
  comparison: Comparison;
  bars: Bar[];
  latest: Bar | null;
  currency: string;
  mode: string;
  source: string;
  session: string;
  suspected_gaps: number;
  stale: boolean;
  symbol: string;
};
const ist = (value: string) =>
  new Date(value).toLocaleString("en-GB", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }) + " IST";
function Workspace() {
  const link = useSearchParams();
  const [term, find] = useState(link.get("symbol") || ""),
    [offset, move] = useState(0),
    [selection, choose] = useState<Coverage>(),
    [period, setPeriod] = useState("1d"),
    [basis, setBasis] = useState("raw"),
    [cutoff, setCutoff] = useState(link.get("day") || "");
  const coverage = useQuery({
    queryKey: ["coverage", term, offset],
    queryFn: () =>
      api<Collection<Coverage>>(
        "market/coverage?q=" +
          encodeURIComponent(term) +
          "&limit=20&offset=" +
          offset,
      ),
  });
  const chosen =
    selection ??
    coverage.data?.items.find(
      (c) =>
        String(c.asset_id) === link.get("asset") &&
        c.source === link.get("source") &&
        c.timeframe === "1d" &&
        c.mode !== "simulated",
    );
  const { data: today } = useQuery({
    queryKey: ["ist-date"],
    queryFn: () => new Date(Date.now() + 19800000).toISOString().slice(0, 10),
    refetchInterval: 60000,
  });
  const asOf =
    cutoff && cutoff !== today
      ? new Date(cutoff + "T23:59:59.999+05:30").toISOString()
      : "";
  const rates = useQuery({
    queryKey: ["reference", asOf],
    queryFn: () =>
      api<Collection<Rate>>(
        "economic-indicators?limit=10" +
          (asOf ? "&as_of=" + encodeURIComponent(asOf) : ""),
      ),
  });
  const status = useQuery({
    queryKey: ["status"],
    queryFn: () => api<Source[]>("market/sources"),
  });
  const params = new URLSearchParams({
    asset_id: String(chosen?.asset_id),
    source: chosen?.source ?? "",
    timeframe: period,
    basis,
    limit: "500",
  });
  if (asOf) params.set("as_of", asOf);
  const path = "market/technical?" + params;
  const series = useQuery({
    queryKey: [path],
    queryFn: () => api<Series>(path),
    enabled: !!chosen && (!cutoff || !!today),
  });
  const data = series.data;
  return (
    <div className="app">
      <main className="stack">
        <div className="row wrap">
          <Link className="more" href="/">
            <ArrowLeft /> Demo dashboard
          </Link>
          <h1>Stored market data</h1>
          <Link className="more" href="/explore">Market explorer ↗</Link>
          <button
            className="chip end"
            onClick={() => {
              coverage.refetch();
              rates.refetch();
              status.refetch();
              if (chosen) series.refetch();
            }}
          >
            Refresh
          </button>
        </div>
        <Panel
          title="Price coverage"
          action={
            <input
              type="search"
              aria-label="Search stored symbols"
              placeholder="Find a symbol"
              value={term}
              onChange={(e) => {
                find(e.target.value);
                move(0);
              }}
            />
          }
        >
          {coverage.isError ? (
            <p role="alert">Database unavailable. Start the local API.</p>
          ) : coverage.isPending ? (
            <p>Checking coverage…</p>
          ) : !coverage.data.items.length ? (
            <Empty>
              No matching candle series. Import an authorised CSV or use the
              broker adapter.
            </Empty>
          ) : (
            coverage.data.items.map((c) => (
              <button
                key={[c.asset_id, c.source, c.timeframe].join("/")}
                className="quote wrap w-full"
                onClick={() => {
                  choose(c);
                  setPeriod(c.timeframe);
                  setBasis("raw");
                }}
              >
                <b>
                  {c.code} · {c.symbol} · {c.timeframe}
                </b>
                <span className={c.mode === "simulated" ? "amber" : "muted"}>
                  {c.source} · {c.mode}
                </span>
                <small>
                  {c.count} bars · {c.first.slice(0, 10)} –{" "}
                  {c.last.slice(0, 10)}
                </small>
              </button>
            ))
          )}
          <div className="row">
            <button disabled={!offset} onClick={() => move(offset - 20)}>
              Previous
            </button>
            <button
              disabled={!coverage.data?.next_offset}
              onClick={() => move(offset + 20)}
            >
              Next
            </button>
          </div>
        </Panel>
        {chosen && (
          <Panel
            title={chosen.symbol + " · " + chosen.source + " · " + chosen.mode}
          >
            <div className="row wrap">
              <Select
                label="Stored timeframe"
                value={period}
                items={
                  chosen.timeframe === "1d"
                    ? ["1d", "1w", "1mo"]
                    : [chosen.timeframe]
                }
                onChange={setPeriod}
              />
              <Select
                label="Price basis"
                value={basis}
                items={["raw", "adjusted"]}
                onChange={setBasis}
              />
              {chosen.timeframe === "1d" && (
                <Link className="more" href={{ pathname: "/explore", query: {
                  symbol: chosen.symbol, asset: chosen.asset_id, source: chosen.source,
                } }}>Explore latest raw history ↗</Link>
              )}
              As of (IST)
              <input
                type="date"
                aria-label="As of"
                max={today}
                value={cutoff}
                onChange={(e) => setCutoff(e.target.value)}
              />
              <button className="more" onClick={() => setCutoff("")}>
                Latest
              </button>
            </div>
            {series.isError ? (
              <p role="alert">{series.error.message}</p>
            ) : series.isPending ? (
              <p>Loading history…</p>
            ) : !data?.latest ? (
              <Empty>No published bars for this cutoff.</Empty>
            ) : (
              <>
                <div className="metrics">
                  <div>
                    Close · {data.currency}
                    <strong>{num(data.latest.close)}</strong>
                  </div>
                  <div>
                    Age check
                    <strong className={data.stale ? "amber" : ""}>
                      {data.stale ? "Stale" : "Within window"}
                    </strong>
                  </div>
                  <div>
                    Possible gaps<strong>{data.suspected_gaps}</strong>
                  </div>
                  <div>
                    Session<strong>{data.session}</strong>
                  </div>
                </div>
                <p>
                  Observed {ist(data.latest.observed_at)} · Available{" "}
                  {ist(data.latest.available_at)} · Imported{" "}
                  {ist(data.latest.ingested_at)}
                </p>
                {data.analysis && (
                  <Studies
                    key={path}
                    bars={data.bars}
                    frame={period}
                    metrics={data.analysis}
                    comparison={data.comparison}
                  />
                )}
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Recent bars",
                          "Open",
                          "High",
                          "Low",
                          "Close",
                          "Volume",
                        ].map((s) => (
                          <th key={s}>{s}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {data.bars
                        .slice(-5)
                        .reverse()
                        .map((b) => (
                          <tr key={b.observed_at}>
                            <td>{ist(b.observed_at)}</td>
                            <td>{b.open}</td>
                            <td>{b.high}</td>
                            <td>{b.low}</td>
                            <td>{b.close}</td>
                            <td>{b.volume ?? "—"}</td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </Panel>
        )}
        <Panel title="Reference observations">
          {rates.isError ? (
            <p>API unavailable</p>
          ) : rates.data?.items.length ? (
            rates.data.items.map((r) => (
              <div className="quote wrap" key={r.id}>
                <b>
                  {r.series} · {Number(r.value)} {r.unit}
                </b>
                <span>{r.source}</span>
                <small>
                  {r.observed_at.slice(0, 10)} · Available {ist(r.available_at)}
                </small>
              </div>
            ))
          ) : (
            <p>No observations loaded.</p>
          )}
        </Panel>
        <Panel title="Source configuration">
          {status.data?.map((s) => (
            <div className="quote wrap" key={s.name}>
              <b>{s.name}</b>
              <span>
                {!s.key_required
                  ? "No key"
                  : s.configured
                    ? "Credentials present"
                    : "API credentials required"}
              </span>
              <small>
                {s.last_ingestion
                  ? ist(s.last_ingestion)
                  : "No recorded daily import"}
              </small>
            </div>
          ))}
          {status.isError && <p>API unavailable</p>}
          <p>
            CSV coverage appears above. Availability for undated releases uses
            retrieval time. Unconfigured holidays can appear as suspected gaps.
          </p>
        </Panel>
      </main>
    </div>
  );
}
export default function Data() {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
  );
  return (
    <QueryClientProvider client={client}>
      <Suspense>
        <Workspace />
      </Suspense>
    </QueryClientProvider>
  );
}
