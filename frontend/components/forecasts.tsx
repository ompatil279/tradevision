"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw, FlaskConical } from "lucide-react";
import { api } from "@/lib/api";
import { Panel, Select, Tabs, num } from "./common";
import "./forecasts.css";

type Scores = Record<string, number>;
type Factor = { name: string; points: number };
type Run = {
  model_version: string;
  prediction_timestamp: string;
  validation: string;
  source: string | null;
  unit: string;
  close_at?: string;
  data_age_hours: number;
  stale: boolean;
  sessions: number;
  rmse?: Scores;
  log_loss: Scores;
  brier: number;
  weights: Scores;
  importance: Scores;
  coverage: number;
  volatility_model: string;
  volatility_rmse: number;
  samples: number[];
  test_start: string;
  test_end: string;
  prediction?: {
    current_price: number;
    expected_price: number;
    expected_return: number;
    expected_volatility: number;
    interval: number[];
    sideways: number;
    probabilities: Scores;
    supporting: Factor[];
    opposing: Factor[];
    shap_base: number;
  };
};
type Report = { assets: string[]; horizons: number[]; runs: Run[] };
function Ranking({ scores }: { scores: Scores }) {
  const rows = Object.entries(scores).sort((a, b) => a[1] - b[1]);
  return (
    <>
      {rows.map(([name, n]) => (
        <div className="forecastScore" key={name}>
          <span>{name}</span>
          <meter value={n} max={rows.at(-1)?.[1] || 1} />
          <b>{n.toFixed(4)}</b>
        </div>
      ))}
    </>
  );
}
function date(s: string) {
  return new Date(s).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}
export default function Forecasts() {
  const [asset, change] = useState("NIFTY 50"),
    [h, set] = useState("1D");
  const days = parseInt(h);
  const query = useQuery({
    queryKey: ["experiments", asset, h],
    queryFn: () =>
      api<Report>(
        `forecasts?asset=${encodeURIComponent(asset)}&horizon=${days}`,
      ),
    refetchInterval: 60000,
    retry: 1,
  });
  const data = query.data,
    r = data?.runs[0],
    p = r?.prediction;
  return (
    <div className="forecastDesk">
      <Panel
        title="Experimental · Step 11"
        icon={<FlaskConical size={16} />}
        action={
          <button
            aria-label="Refresh experiments"
            onClick={() => query.refetch()}
          >
            <RefreshCw size={14} />
          </button>
        }
      >
        <div className="row wrap">
          <Select
            label="Forecast asset"
            items={data?.assets ?? [asset]}
            value={asset}
            onChange={change}
          />
          <Tabs
            items={(data?.horizons ?? [1, 3, 5, 21]).map((n) => n + "D")}
            value={h}
            set={set}
          />
        </div>
        {query.isError ? (
          <p role="alert">
            Unable to refresh experiments. Retry using the refresh button.
          </p>
        ) : query.isPending ? (
          <p>Checking the model registry…</p>
        ) : (
          <>
            <div className="forecastHead">
              <strong>
                {asset} · {days} session{days > 1 ? "s" : ""}
              </strong>
              <span>{r?.validation ?? "No experiment recorded"}</span>
            </div>
            {r && (
              <small>
                Run {date(r.prediction_timestamp)} IST · {r.model_version}
              </small>
            )}
            {r?.close_at && (
              <small>
                {r.source} · {r.sessions} closes · Latest {date(r.close_at)} IST
                · {r.data_age_hours} h old {r.stale ? "· Stale" : ""}
              </small>
            )}
            {!p && !r?.rmse && (
              <>
                <p>
                  Import timestamped daily closes and exchange holidays. Each
                  horizon needs at least 600 complete labelled sessions.
                </p>
                <code>
                  docker compose run --rm --build trainer --asset &quot;{asset}
                  &quot; --horizon {days}
                </code>
              </>
            )}
            <small>
              Experimental research only. Review holdout evidence in
              Backtesting.
            </small>
          </>
        )}
      </Panel>
      {!query.isError && r && (
        <>
          {p && (
            <>
              <div className="forecastPair">
                <Panel title={"Price outlook · " + r.unit}>
                  <div className="forecastHead">
                    <strong>
                      {num(p.current_price)} → {num(p.expected_price)}
                    </strong>
                    <span>{num(p.expected_return)}%</span>
                  </div>
                  <p>80% target interval · {p.interval.map(num).join(" – ")}</p>
                  <small>
                    Expected volatility {num(p.expected_volatility)}% over{" "}
                    {days} {days === 1 ? "session" : "sessions"}
                  </small>
                </Panel>
                <Panel title="Calibrated direction">
                  {["bullish", "sideways", "bearish"].map((k) => (
                    <div className="forecastScore" key={k}>
                      {k}
                      <span className="probTrack" aria-hidden="true">
                        <span
                          className={k}
                          style={{ width: p.probabilities[k] + "%" }}
                        />
                      </span>
                      <b>{num(p.probabilities[k])}%</b>
                    </div>
                  ))}
                  <small>Sideways band ±{num(p.sideways)}%</small>
                </Panel>
              </div>
              <Panel title="Return drivers · SHAP">
                <div className="forecastPair">
                  {(["supporting", "opposing"] as const).map((k) => (
                    <div key={k}>
                      <b>{k === "supporting" ? "Supporting" : "Opposing"}</b>
                      {p[k].length ? (
                        p[k].map((f) => (
                          <p key={f.name}>
                            {f.name} · {f.points.toFixed(3)} pp
                          </p>
                        ))
                      ) : (
                        <p>None</p>
                      )}
                    </div>
                  ))}
                </div>
                <small>
                  Largest contributions relative to {p.shap_base.toFixed(3)}%
                  model base. Associations only.
                </small>
              </Panel>
            </>
          )}
          {r.rmse && (
            <>
              <Panel title="Final evaluation">
                <p>
                  {date(r.test_start)} – {date(r.test_end)} IST
                </p>
                <small>
                  Fit / calibration / test · {r.samples.join(" / ")} sessions
                </small>
                <p>
                  Interval coverage {num(100 * r.coverage)}% ·{" "}
                  {r.volatility_model} volatility RMSE {num(r.volatility_rmse)}{" "}
                  pp
                </p>
                <small>
                  Lower scores are better. Publication requires beating every
                  baseline on both tasks.
                </small>
              </Panel>
              <div className="forecastPair">
                <Panel title="Return RMSE · percentage points">
                  <Ranking scores={r.rmse} />
                </Panel>
                <Panel title="Direction · log loss">
                  <Ranking scores={r.log_loss} />
                  <small>Multiclass Brier score · {r.brier.toFixed(4)}</small>
                </Panel>
              </div>
              <Panel title="Ensemble weights">
                <div className="row wrap">
                  {Object.entries(r.weights).map(([n, v]) => (
                    <span key={n}>
                      {n} · {num(v * 100)}%
                    </span>
                  ))}
                </div>
                <small>
                  Top features ·{" "}
                  {Object.entries(r.importance)
                    .sort((a, b) => b[1] - a[1])
                    .slice(0, 5)
                    .map(([k]) => k)
                    .join(" · ")}
                </small>
              </Panel>
            </>
          )}
          {data && data.runs.length > 1 && (
            <Panel title="Previous experiments">
              {data.runs.slice(1).map((a) => (
                <p key={a.model_version}>
                  {date(a.prediction_timestamp)} IST · {a.model_version} ·{" "}
                  {a.validation}
                </p>
              ))}
            </Panel>
          )}
        </>
      )}
    </div>
  );
}
