"use client";
import { useState, useRef, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUp,
  BookOpen,
  ChartNoAxesCombined,
  FlaskConical,
  LockKeyhole,
  MessageSquarePlus,
  Network,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { init, use as register } from "echarts/core";
import { LineChart, BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { Panel, Select, Tabs, num, tone } from "./common";
import { api } from "@/lib/api";
import "./copilot.css";

register([
  LineChart,
  BarChart,
  GridComponent,
  TooltipComponent,
  CanvasRenderer,
]);
type Options = {
  assets: string[];
  shocks: Record<string, { default: number; unit: string }>;
};
type Context = {
  assets: string[];
  horizon: number;
  tool?: string;
  factor?: string;
  shock?: number;
};
type Chart = { title: string; points: [string, number][]; kind: string };
type Answer = {
  conclusion: string;
  evidence: {
    kind: string;
    text: string;
    source: string;
    timestamp: string;
    url: string | null;
  }[];
  charts: Chart[];
  risks: string[];
  alternatives: string[];
  as_of: string;
  context: Context;
  tools: string[];
  engine: string;
  scenario: null | {
    results: Record<
      string,
      { samples: number; cases: null | Record<string, number> }
    >;
  };
};
type Turn = { question: string; answer: Answer };
const stamp = (v: string) =>
  new Date(v).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }) + " IST";
const starters = [
  "What is the prediction for NIFTY tomorrow?",
  "Will gold increase next week?",
  "Why is silver falling?",
  "Which sectors may benefit from lower crude prices?",
  "What happened during similar geopolitical events?",
  "Compare Reliance, TCS and Infosys.",
  "Why did yesterday’s prediction fail?",
  "What are the risks in my portfolio?",
];
function Figure({ chart }: { chart: Chart }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const plot = init(ref.current!);
    plot.setOption({
      animation: false,
      tooltip: {
        trigger: "axis",
        renderMode: "richText",
        confine: true,
        valueFormatter: (v: number) => num(v),
      },
      grid: { top: 14, left: 8, right: 14, bottom: 6, containLabel: true },
      xAxis: {
        type: "category",
        data: chart.points.map(([k]) => k),
        axisLabel: {
          color: "#94a3b8",
          hideOverlap: true,
          formatter: (s: string) => s.slice(0, 14),
        },
      },
      yAxis: {
        type: "value",
        scale: chart.kind === "line",
        axisLabel: { color: "#94a3b8" },
        splitLine: { lineStyle: { color: "#8494aa30" } },
      },
      series: [
        {
          name: chart.title,
          type: chart.kind,
          showSymbol: false,
          color: "#3b82f6",
          barMaxWidth: 52,
          data: chart.points.map(([, value]) =>
            chart.kind === "bar"
              ? {
                  value,
                  itemStyle: { color: value < 0 ? "#ef4444" : "#3b82f6" },
                }
              : value,
          ),
        },
      ],
    });
    const observer = new ResizeObserver(() => plot.resize());
    observer.observe(ref.current!);
    return () => {
      observer.disconnect();
      plot.dispose();
    };
  }, [chart]);
  return (
    <figure>
      <figcaption>{chart.title}</figcaption>
      <div ref={ref} style={{ height: 192, overflow: "hidden" }} />
    </figure>
  );
}
function Reply({ answer: a }: Turn) {
  return (
    <article className="copilotAnswer">
      <div className="row wrap">
        <Sparkles size={15} className="blue" />
        <strong>Copilot</strong>
        {a.scenario && <span className="amber">Hypothetical</span>}
        {a.context.tool === "portfolio" && (
          <span className="amber">Private</span>
        )}
        <small>{stamp(a.as_of)}</small>
      </div>
      <p className="copilotConclusion">{a.conclusion}</p>
      {a.scenario && Object.keys(a.scenario.results).length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["Target", "N", "Pessimistic", "Base", "Optimistic"].map(
                  (x) => (
                    <th key={x}>{x}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {Object.entries(a.scenario.results).map(([name, r]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td>{r.samples}</td>
                  {["Pessimistic", "Base", "Optimistic"].map((k) => (
                    <td key={k} className={r.cases ? tone(r.cases[k]) : ""}>
                      {r.cases ? num(r.cases[k]) + "%" : "—"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {a.charts.map((c, i) => (
        <Figure chart={c} key={i} />
      ))}
      {a.evidence.length > 0 && (
        <details open={a.evidence.length <= 5}>
          <summary>Evidence and sources · {a.evidence.length}</summary>
          {a.evidence.map((e, i) => (
            <div className="copilotFact" key={i}>
              <p>{e.text}</p>
              <small>
                [{i + 1}]{" "}
                {e.url ? (
                  <a
                    href={e.url}
                    className="blue"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {e.source} ↗
                  </a>
                ) : (
                  e.source
                )}{" "}
                · {stamp(e.timestamp)}
              </small>
            </div>
          ))}
        </details>
      )}
      <div className="copilotNotes">
        <div>
          <strong>Alternatives</strong>
          {a.alternatives.map((v, i) => (
            <p key={i}>{v}</p>
          ))}
        </div>
        <div>
          <strong>Risks & limits</strong>
          {a.risks.map((v, i) => (
            <p key={i}>{v}</p>
          ))}
        </div>
      </div>
      <details>
        <summary>Tools · {a.tools.join(" + ")}</summary>
        <p>
          {a.context.assets.join(", ")} · {a.context.horizon} session(s) ·{" "}
          {a.engine === "offline"
            ? "Local evidence templates"
            : a.engine + " evidence selection"}
        </p>
      </details>
    </article>
  );
}
function Simulator({
  options,
  busy,
  send,
}: {
  options: Options;
  busy: boolean;
  send: (q: string, s: Context) => void;
}) {
  const [asset, pick] = useState("NIFTY 50"),
    [factor, change] = useState("Crude oil"),
    [amount, set] = useState("20"),
    [days, horizon] = useState("5D");
  const unit = options.shocks[factor].unit;
  return (
    <Panel title="What-if simulator" icon={<FlaskConical size={16} />}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(
            `What if ${factor} changes by ${amount} ${unit}? · ${asset} · ${days}`,
            {
              assets: [asset],
              horizon: parseInt(days),
              factor,
              shock: Number(amount),
            },
          );
        }}
      >
        <label>
          Target
          <Select
            label="Simulation target"
            items={options.assets}
            value={asset}
            onChange={pick}
          />
        </label>
        <label>
          Shock
          <Select
            label="Shock factor"
            items={Object.keys(options.shocks)}
            value={factor}
            onChange={(v) => {
              change(v);
              set(String(options.shocks[v].default));
            }}
          />
        </label>
        <label>
          Change · {unit}
          <input
            aria-label="Shock amount"
            type="number"
            step="any"
            required
            min={-10000000}
            max={10000000}
            value={amount}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <small>Trading sessions</small>
        <Tabs items={["1D", "3D", "5D", "21D"]} value={days} set={horizon} />
        <button className="copilotRun" disabled={busy}>
          Run scenario
        </button>
      </form>
      <small>
        Hypothetical research. Estimates require at least 20 non-overlapping
        windows and a shock inside the historical range.
      </small>
    </Panel>
  );
}
export default function Copilot() {
  const [turns, save] = useState<Turn[]>([]),
    [question, write] = useState(""),
    [pending, wait] = useState(""),
    [error, warn] = useState(""),
    [login, requireLogin] = useState("");
  const options = useQuery({
    queryKey: ["copilotOptions"],
    queryFn: () => api<Options>("copilot/options"),
  });
  const busy = !!pending;
  const anchor = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (turns.length) anchor.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);
  async function send(q: string, simulation?: Context, credentials?: FormData) {
    if (!q.trim() || busy) return;
    warn("");
    wait(q);
    requireLogin("");
    let token = "";
    try {
      if (credentials) {
        const auth = await api<{ access_token: string }>(
          "auth/login",
          "",
          "POST",
          {
            email: credentials.get("email"),
            password: credentials.get("password"),
          },
        );
        token = auth.access_token;
      }
      const answer = await api<Answer>("copilot/ask", token, "POST", {
        question: q,
        context: turns.at(-1)?.answer.context,
        simulation,
      });
      save((prev) => [...prev.slice(-11), { question: q, answer }]);
      write("");
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Request failed";
      if (msg === "Sign in required" || credentials) requireLogin(q);
      if (msg !== "Sign in required") warn(msg);
    } finally {
      if (token)
        await api("auth/logout", token, "POST").catch(() =>
          warn("Could not confirm session closure."),
        );
      wait("");
    }
  }
  return (
    <div className="copilot">
      <Panel
        title="Research chat"
        icon={<Network size={16} />}
        action={
          <button
            disabled={busy}
            className="row"
            onClick={() => {
              save([]);
              write("");
              warn("");
              requireLogin("");
            }}
          >
            <MessageSquarePlus size={15} />
            New chat
          </button>
        }
      >
        {!turns.length && (
          <div className="copilotStart">
            <div className="row">
              <BookOpen size={17} />
              <strong>Explore your stored market data</strong>
            </div>
            <small>
              Choose a question or ask about a supported instrument. Answers use
              available local records.
            </small>
            <div className="copilotQuestions">
              {starters.map((q) => (
                <button key={q} disabled={busy} onClick={() => send(q)}>
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((turn, i) => (
          <div key={i + turn.question + turn.answer.as_of}>
            <div className="copilotQuestion">{turn.question}</div>
            <Reply {...turn} />
          </div>
        ))}
        <div ref={anchor} />
        {pending && <p role="status">Checking stored evidence…</p>}
        {error && (
          <p role="alert" className="down">
            {error}
          </p>
        )}
        {login && (
          <form
            className="copilotLogin"
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const data = new FormData(form);
              form.reset();
              send(login, undefined, data);
            }}
          >
            <div className="row">
              <LockKeyhole size={15} />
              Sign in for this portfolio question
            </div>
            <input
              name="email"
              type="email"
              required
              placeholder="Email"
              aria-label="Account email"
            />
            <input
              name="password"
              type="password"
              required
              autoComplete="current-password"
              placeholder="Password"
              aria-label="Account password"
            />
            <button className="copilotRun">Review private portfolio</button>
            <small>
              Credentials go to local authentication only. Use New chat to clear
              private responses.
            </small>
          </form>
        )}
        <form
          className="copilotComposer"
          onSubmit={(e) => {
            e.preventDefault();
            send(question);
          }}
        >
          <input
            maxLength={750}
            disabled={busy}
            required
            value={question}
            onChange={(e) => write(e.target.value)}
            aria-label="Research question"
            placeholder="Ask about markets, models or a scenario…"
          />
          <button
            aria-label="Send question"
            disabled={busy || !question.trim()}
          >
            <ArrowUp size={17} />
          </button>
        </form>
        <small>
          Read-only research · Last 12 turns in memory. Never enter secrets in
          chat.
        </small>
      </Panel>
      <div className="copilotSide">
        {options.data ? (
          <Simulator options={options.data} busy={busy} send={send} />
        ) : (
          <Panel title="What-if simulator">
            {options.isError ? (
              <button onClick={() => options.refetch()}>
                Retry loading scenarios
              </button>
            ) : (
              "Loading factors…"
            )}
          </Panel>
        )}
        <Panel title="Evidence policy" icon={<ShieldCheck size={16} />}>
          <p>
            Private positions stay local. Optional models can select a source
            category only. Estimates are withheld when evidence is insufficient.
          </p>
        </Panel>
        <Panel title="Research tools" icon={<ChartNoAxesCombined size={16} />}>
          <small>
            Try technical analysis, news, global markets, decisions or a
            backtest. Follow up with another asset or horizon.
          </small>
        </Panel>
      </div>
    </div>
  );
}
