"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Network, RefreshCw, ChevronDown } from "lucide-react";
import { api } from "@/lib/api";
import { Panel, Select, Tabs, num } from "./common";
import "./decisions.css";

type Agent = {
  agent: string;
  timestamp: string;
  analysis: string;
  direction: string;
  quality: string;
  uncertainty: string;
  supporting: string[];
  opposing: string[];
  sources: string[];
  limitations: string[];
  role: string;
  details: {
    checks?: Record<string, boolean>;
    observations?: Record<string, number>;
    overlap?: Record<string, number | null>;
    forecast?: { probabilities: number[] };
  };
};
type Setup = {
  close: number;
  forecast_range: number[];
  entry: number[];
  exit: number[];
  stop: number;
  reward_per_risk: number;
  invalidation: string[];
  comparable: {
    count: number;
    median_pct: number;
    positive_pct: number;
    worst_pct: number;
    best_pct: number;
  };
};
type Decision = {
  asset: string;
  assets: string[];
  horizon: number;
  as_of: string;
  version: string | null;
  mode: string;
  unit: string;
  classification: string;
  agents: Agent[];
  setup: Setup | null;
  events: { key: string; time: string; source: string }[];
  regimes: string[];
  conflicts: string[];
  fresh: boolean;
};
const stamp = (s: string) =>
  new Date(s).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }) + " IST";
const color = (s: string) =>
  s.toLowerCase().includes("bullish")
    ? "up"
    : s.toLowerCase().includes("bearish")
      ? "down"
      : s === "No trade"
        ? "amber"
        : "muted";
function List({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <small>{title}</small>
      {items.length ? (
        items.map((x, i) => <p key={i}>{x}</p>)
      ) : (
        <p className="muted">None recorded</p>
      )}
    </div>
  );
}
function Breakdown({ a }: { a: Agent }) {
  const d = a.details;
  return (
    <details>
      <summary>
        <strong>{a.agent}</strong>
        <span className={color(a.direction)}>{a.direction}</span>
        <span className="muted">{a.role}</span>
        <ChevronDown size={14} />
      </summary>
      <div className="agentBody">
        <small>
          {a.quality} · {stamp(a.timestamp)}
        </small>
        <p>{a.analysis}</p>
        {d.observations && (
          <div className="row wrap">
            {Object.entries(d.observations).map(([k, v]) => (
              <span key={k}>
                {k} · {v.toFixed(3)}
              </span>
            ))}
          </div>
        )}
        {d.forecast && (
          <p>
            {["Down", "Sideways", "Up"]
              .map(
                (v, i) =>
                  v + " " + num(d.forecast!.probabilities[i] * 100) + "%",
              )
              .join(" · ")}
          </p>
        )}
        {d.checks &&
          Object.entries(d.checks).map(([k, v]) => (
            <p key={k}>
              <span className={v ? "up" : "down"}>{v ? "Pass" : "Fail"}</span> ·{" "}
              {k}
            </p>
          ))}
        {d.overlap &&
          Object.entries(d.overlap).map(([k, v]) => (
            <p key={k}>
              Overlap with {k} ·{" "}
              {v === null
                ? "limited shared history"
                : v.toFixed(2) + " rank correlation"}
            </p>
          ))}
        <div className="decisionPair">
          <List title="Support" items={a.supporting} />
          <List title="Counterevidence" items={a.opposing} />
        </div>
        <small>Uncertainty</small>
        <p>{a.uncertainty}</p>
        <List title="Limitations" items={a.limitations} />
        <small>Sources</small>
        {a.sources.length
          ? a.sources.map((s, i) => (
              <p key={i}>
                {/^https?:\/\//i.test(s) ? (
                  <a
                    className="blue"
                    href={s}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {s}
                  </a>
                ) : (
                  s
                )}
              </p>
            ))
          : "Unavailable"}
      </div>
    </details>
  );
}
function Plan({ plan, unit }: { plan: Setup; unit: string }) {
  const c = plan.comparable;
  return (
    <Panel title={"Paper research levels · " + unit}>
      <div className="decisionLevels">
        {Object.entries({
          "Reference close": [plan.close],
          "80% target range": plan.forecast_range,
          "Entry zone": plan.entry,
          "Exit zone": plan.exit,
          "Stop-loss": [plan.stop],
        }).map(([name, values]) => (
          <div key={name}>
            <small>{name}</small>
            <strong>{values.map(num).join(" – ")}</strong>
          </div>
        ))}
        <div>
          <small>Risk to reward at close</small>
          <strong>1 : {num(plan.reward_per_risk)}</strong>
        </div>
      </div>
      <small>Comparable holdout outcomes</small>
      <p>
        {c.count} cases · {num(c.median_pct)}% median · {num(c.positive_pct)}%
        positive · {num(c.worst_pct)}% to {num(c.best_pct)}%
      </p>
      <List title="Invalidation" items={plan.invalidation} />
      <small>
        Illustrative levels only. The replay evaluated the ensemble under a
        different execution rule.
      </small>
    </Panel>
  );
}
function Report({ d }: { d: Decision }) {
  const [filter, set] = useState("All");
  const master = d.agents.at(-1)!;
  const visible = d.agents.filter(
    (a) =>
      filter === "All" ||
      (filter === "Used"
        ? [
            "Independent",
            "Anchor",
            "Safety check",
            "Decision",
            "Diagnostic",
          ].includes(a.role)
        : ["Grouped", "Excluded", "Context"].includes(a.role)),
  );
  return (
    <>
      <div className="decisionPair">
        <Panel
          title={
            d.asset +
            " · " +
            d.horizon +
            " session" +
            (d.horizon === 1 ? "" : "s")
          }
          icon={<Network size={16} />}
        >
          <strong className={"decisionVerdict " + color(d.classification)}>
            {d.classification}
          </strong>
          <p>{master.analysis}</p>
          {master.limitations.map((s) => (
            <p key={s} className="muted">
              {s}
            </p>
          ))}
          <small>
            {d.fresh ? "Current snapshot" : "No current replay"} ·{" "}
            {d.version ?? "No archive"} · {stamp(d.as_of)}
          </small>
        </Panel>
        <Panel title="Market conditions & releases">
          <p>{d.regimes.join(" · ") || "Regime unavailable"}</p>
          {d.events.length ? (
            d.events.map((e, i) => (
              <p key={i}>
                {e.key} · {stamp(e.time)} · {e.source}
              </p>
            ))
          ) : (
            <small>
              No upcoming release recorded in this window. Coverage may be
              incomplete.
            </small>
          )}
          <List title="Conflicting signals" items={d.conflicts} />
        </Panel>
      </div>
      {d.setup && <Plan plan={d.setup} unit={d.unit} />}
      <Panel title="Decision rationale" link="backtesting">
        <div className="decisionPair">
          <List title="Supporting reasons" items={master.supporting} />
          <List
            title="Risk factors"
            items={[...new Set([...master.opposing, ...d.agents[10].opposing])]}
          />
        </div>
        {!d.setup && (
          <small>
            Levels withheld. A directional setup requires a fresh validated
            forecast, independent support and clearance of all risk checks.
          </small>
        )}
        {!d.version && (
          <details>
            <summary>How to generate a replay</summary>
            <code>
              docker compose run --rm --build --entrypoint python trainer -m
              machine_learning.backtest --asset &quot;{d.asset}&quot; --horizon{" "}
              {d.horizon}
            </code>
            <p>
              Import authorised history first. Validation also requires a dated
              execution tape. See docs/BACKTESTING.md.
            </p>
          </details>
        )}
      </Panel>
      <Panel
        title="Agent evidence"
        action={
          <Tabs items={["All", "Used", "Other"]} value={filter} set={set} />
        }
      >
        <small>
          Open an agent to inspect its evidence. Related signals are grouped.
          Only out-of-sample corroboration can support the frozen model.
        </small>
        <div className="agentList">
          {visible.map((a) => (
            <Breakdown key={a.agent} a={a} />
          ))}
        </div>
      </Panel>
    </>
  );
}
export default function Decisions() {
  const [asset, change] = useState("NIFTY 50"),
    [h, set] = useState("1D");
  const q = useQuery({
    queryKey: ["decision", asset, h],
    queryFn: () =>
      api<Decision>(
        `decisions?asset=${encodeURIComponent(asset)}&horizon=${parseInt(h)}`,
      ),
    retry: 1,
    refetchInterval: 60000,
  });
  return (
    <div className="decisionDesk">
      <Panel
        title="Research & paper trading only"
        action={
          <button aria-label="Refresh assessment" onClick={() => q.refetch()}>
            <RefreshCw size={15} />
          </button>
        }
      >
        <div className="row wrap">
          <Select
            label="Decision asset"
            value={asset}
            items={q.data?.assets ?? [asset]}
            onChange={change}
          />
          <Tabs items={["1D", "3D", "5D", "21D"]} value={h} set={set} />
        </div>
      </Panel>
      {q.isPending ? (
        <p>Checking evidence…</p>
      ) : q.isError ? (
        <p role="alert">Assessment unavailable. Refresh to retry.</p>
      ) : (
        <Report key={asset + h} d={q.data} />
      )}
    </div>
  );
}
