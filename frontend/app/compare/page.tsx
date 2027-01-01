"use client";
import { useMemo, useState } from "react";
import {
  ArrowLeftRight,
  GitCompareArrows,
  Upload,
  Download,
  RotateCcw,
} from "lucide-react";
import ResearchShell from "@/components/research-shell";
import { candles, instruments } from "@/lib/mock-data";
import { readPrices } from "@/lib/explore-csv";
import { calendarDay } from "@/lib/explore";
import { align, compare } from "@/lib/pairs";
import "../explore/explore.css";
import "./compare.css";

type Series = { name: string; rows: { day: string; close: number }[] };
const demo = instruments.map((q) => ({
  name: q.symbol,
  rows: candles(q, "1D", 253).map((b) => ({
    day: new Date(b.time * 1000).toISOString().slice(0, 10),
    close: b.close,
  })),
}));
const fmt = (x: number | null) => (x === null ? "—" : x.toFixed(2));
const sign = (x: number) => (x > 0 ? "+" : "") + fmt(x);
type Points = ReturnType<typeof compare>["points"];

function Chart({ points, window }: { points: Points; window: number }) {
  const [focus, setFocus] = useState<number | null>(null);
  const end = points.length - 1,
    i = focus ?? end,
    p = points[i];
  const { low, high, lines } = useMemo(() => {
    let low = 100,
      high = 100;
    for (const q of points) {
      low = Math.min(low, q.asset, q.benchmark);
      high = Math.max(high, q.asset, q.benchmark);
    }
    const pad = Math.max(0.1, (high - low) * 0.1);
    low -= pad;
    high += pad;
    const lines = (["asset", "benchmark", "rolling"] as const).map((key) => {
      let pen = false;
      return points
        .map((q, j) => {
          const v = q[key];
          if (v === null) {
            pen = false;
            return "";
          }
          const cmd = pen ? "L" : "M";
          pen = true;
          return (
            cmd +
            ((1000 * j) / end).toFixed(2) +
            " " +
            (key === "rolling"
              ? 50 - 48 * v
              : (240 * (high - v)) / (high - low)
            ).toFixed(2)
          );
        })
        .join(" ");
    });
    return { low, high, lines };
  }, [points, end]);
  return (
    <div className="pairChart" onPointerLeave={() => setFocus(null)}>
      <div className="pairLegend">
        <time>{p.day}</time>
        <b>● A　{fmt(p.asset)}</b>
        <b>● B　{fmt(p.benchmark)}</b>
      </div>
      <div
        className="pairTrack"
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setFocus(
            Math.max(
              0,
              Math.min(end, Math.round(((e.clientX - r.left) / r.width) * end)),
            ),
          );
        }}
      >
        <div className="priceCanvas">
          {[0, 1, 2, 3, 4].map((j) => (
            <span key={j} style={{ top: j * 25 + "%" }}>
              {fmt(high - ((high - low) * j) / 4)}
            </span>
          ))}
          <svg
            viewBox="0 0 1000 240"
            preserveAspectRatio="none"
            aria-label="Indexed closing prices"
            role="img"
          >
            <defs>
              <linearGradient id="pairShade" x2="0" y2="1">
                <stop stopColor="var(--ice)" stopOpacity=".17" />
                <stop offset="1" stopColor="var(--ice)" stopOpacity="0" />
              </linearGradient>
            </defs>
            <path d={lines[0] + " L1000 240 L0 240 Z"} fill="url(#pairShade)" />
            {[1, 0].map((k) => (
              <path
                key={k}
                fill="none"
                stroke={k ? "var(--violet)" : "var(--ice)"}
                d={lines[k]}
                vectorEffect="non-scaling-stroke"
                strokeWidth="2.25"
              />
            ))}
          </svg>
          {[p.asset, p.benchmark].map((v, k) => (
            <i
              key={k}
              style={{
                left: (100 * i) / end + "%",
                top: (100 * (high - v)) / (high - low) + "%",
                color: k ? "var(--violet)" : "var(--ice)",
              }}
            />
          ))}
        </div>
        <div className="rollingBand">
          <strong>
            {window}-interval correlation　{fmt(p.rolling)}
          </strong>
          {end < window ? (
            <p>Needs {window + 1} shared closes</p>
          ) : (
            <svg
              viewBox="0 0 1000 100"
              preserveAspectRatio="none"
              role="img"
              aria-label="Rolling correlation"
            >
              <path
                d={lines[2]}
                stroke="var(--pairBlue)"
                fill="none"
                strokeWidth="2"
                vectorEffect="non-scaling-stroke"
              />
            </svg>
          )}
          {p.rolling !== null && (
            <i
              style={{
                left: (100 * i) / end + "%",
                top: 50 - 48 * p.rolling + "%",
                color: "var(--pairBlue)",
              }}
            />
          )}
        </div>
        <div className="pairCursor" style={{ left: (100 * i) / end + "%" }} />
      </div>
      <input
        aria-label="Inspect shared date"
        aria-valuetext={p.day}
        type="range"
        value={i}
        min={0}
        max={end}
        onChange={(e) => setFocus(+e.target.value)}
      />
      <div className="pairEnds">
        <span>{points[0].day}</span>
        <span>{points[end].day}</span>
      </div>
    </div>
  );
}

function save(points: Points, window: number, local: boolean) {
  const rows = points.map((p) =>
    [p.day, p.asset, p.benchmark, p.rolling].join(","),
  );
  const source = local ? "local" : "synthetic";
  const url = URL.createObjectURL(
    new Blob(
      [
        [source + "_date,index_A,index_B,correlation_" + window, ...rows].join(
          "\r\n",
        ),
      ],
      { type: "text/csv" },
    ),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "comparison-" + source + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function Page() {
  const [pair, setPair] = useState<Series[]>([demo[0], demo[2]]);
  const [local, setLocal] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [window, setWindow] = useState(20),
    [limit, setLimit] = useState(0);
  async function open(files: File[]) {
    if (!files.length) return;
    setBusy(true);
    setError("");
    try {
      if (files.length !== 2 || files[0].size + files[1].size > 5000000)
        throw Error("Select exactly two daily CSV files, up to 5 MB combined.");
      const today = calendarDay(new Date().toISOString(), "Asia/Kolkata");
      const data = await Promise.all(
        files.map(async (f) => {
          const parsed = readPrices([await f.text()], today);
          return {
            name: parsed.name === "Local series" ? f.name : parsed.name,
            rows: parsed.rows,
          };
        }),
      );
      setLocal(true);
      setPair(data);
      setLimit(0);
    } catch (e) {
      setError((e as Error).message + " Previous selection retained.");
    } finally {
      setBusy(false);
    }
  }
  const shared = useMemo(() => align(pair[0].rows, pair[1].rows), [pair]);
  const { points, beta, correlation, wins } = useMemo(
    () => compare(shared.slice(-limit), window),
    [shared, window, limit],
  );
  const end = points.length - 1,
    last = points[end];
  return (
    <ResearchShell page="pairLab">
      <header>
        <div>
          <span className="eyebrow">
            <GitCompareArrows /> RELATIVE PERFORMANCE
          </span>
          <h1>Compare markets</h1>
        </div>
        <div className="pairTools">
          {local && (
            <button
              onClick={() => {
                setLocal(false);
                setError("");
                setPair([demo[0], demo[2]]);
              }}
            >
              <RotateCcw /> Demo
            </button>
          )}
          <label className="pairUpload">
            <Upload />
            {busy ? "Reading…" : "Open two CSVs"}
            <input
              disabled={busy}
              type="file"
              multiple
              accept=".csv"
              aria-label="Open two CSVs"
              onChange={(e) => {
                void open(Array.from(e.target.files ?? []));
                e.target.value = "";
              }}
            />
          </label>
        </div>
      </header>
      {error && <p role="alert">{error}</p>}
      <section className="pairBoard">
        <div className="pairPick">
          {pair.map((s, k) => (
            <div key={k}>
              <b>{k ? "B" : "A"}</b>
              {local ? (
                <strong>{s.name}</strong>
              ) : (
                <select
                  aria-label={k ? "Benchmark" : "Asset"}
                  value={s.name}
                  onChange={(e) =>
                    setPair(
                      pair.map((v, j) =>
                        j === k
                          ? demo.find((d) => d.name === e.target.value)!
                          : v,
                      ),
                    )
                  }
                >
                  {demo.map((d) => (
                    <option key={d.name} disabled={pair[1 - k].name === d.name}>
                      {d.name}
                    </option>
                  ))}
                </select>
              )}
            </div>
          ))}
          <button
            aria-label="Swap asset and benchmark"
            onClick={() => setPair([pair[1], pair[0]])}
          >
            <ArrowLeftRight />
          </button>
        </div>
        <div className="pairInfo">
          <b>{local ? "LOCAL CSV" : "SYNTHETIC DEMO"}</b> {shared.length} shared
          dates · Excluded A {pair[0].rows.length - shared.length} / B{" "}
          {pair[1].rows.length - shared.length}
        </div>
        {end < 1 ? (
          <p role="status">
            Need at least two shared dates. Choose overlapping price files.
          </p>
        ) : (
          <div className="pairGrid">
            <div>
              <div className="pairTools">
                <h2>Indexed to 100</h2>
                {[21, 63, 126, 0].map((n) => (
                  <button
                    key={n}
                    aria-pressed={limit === n}
                    disabled={n >= shared.length}
                    onClick={() => setLimit(n)}
                  >
                    {n || "All"}
                  </button>
                ))}
              </div>
              <Chart
                key={limit + "/" + window + "/" + end + "/" + last.day}
                points={points}
                window={window}
              />
            </div>
            <div className="pairStats">
              <h3>{points.length} matched closes</h3>
              {[
                ["A · Return", sign(last.asset - 100) + "%"],
                ["B · Return", sign(last.benchmark - 100) + "%"],
                ["A minus B", sign(last.asset - last.benchmark) + " pp"],
                ["Correlation", fmt(correlation)],
                ["Beta vs B", fmt(beta)],
                ["A outperformed", wins + " / " + end],
              ].map(([label, value]) => (
                <div key={label}>
                  <span>{label}</span>
                  <b>{value}</b>
                </div>
              ))}
              <label>
                Rolling window
                <select
                  value={window}
                  onChange={(e) => setWindow(+e.target.value)}
                >
                  {[5, 20, 60].map((n) => (
                    <option value={n} key={n}>
                      {n} intervals
                    </option>
                  ))}
                </select>
              </label>
              <button onClick={() => save(points, window, local)}>
                <Download /> Export comparison
              </button>
            </div>
          </div>
        )}
      </section>
      <p>
        Choose two Date, Open, High, Low, Close files. Each stays in this tab.
        Dates use IST. Match currencies and adjustment conventions before
        comparing.
      </p>
      <details>
        <summary>Calculation notes</summary>
        <p>
          The controls select the last 21, 63 or 126 shared closes, or all. Each
          line starts at 100. Returns run between consecutive shared closes,
          which may span multiple sessions. No forward filling or FX conversion.
          The summary uses the full selection. Pearson correlation and beta
          (covariance divided by B variance) require at least three returns and
          a nonzero denominator. Gaps in rolling correlation indicate
          insufficient data or constant returns. Matching dates does not align
          exchange closing times or establish causality.
        </p>
      </details>
    </ResearchShell>
  );
}
