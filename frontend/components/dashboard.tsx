import dynamic from "next/dynamic";
import Link from "next/link";
import {
  Sparkles,
  Star,
  Globe2,
  Plus,
  ArrowUpRight,
  TrendingUp,
  TrendingDown,
  Activity,
  Grid2X2,
  Newspaper,
  CalendarDays,
  ShieldAlert,
  Landmark,
  Target,
} from "lucide-react";
import { Panel, Delta, Empty, Quotes, num, type Desk, Jump } from "./common";
import type { Instrument } from "@/lib/mock-data";
export const PriceChart = dynamic(() => import("./chart"), {
  ssr: false,
  loading: () => <div className="panel skeleton">Loading chart…</div>,
});
const Flows = dynamic(() => import("./flows"), { ssr: false });
export const ranked = (a: Instrument[]) =>
  a
    .filter((i) => i.sector)
    .sort((x, y) => Math.abs(y.score) - Math.abs(x.score));
export function Outlook({ desk }: { desk: Desk }) {
  const o = desk.data.outlook;
  return (
    <Panel
      title="AI market outlook"
      icon={<Sparkles className="blue" />}
      action={
        <Link href="/predictions" aria-label="Open AI Predictions">
          <ArrowUpRight />
        </Link>
      }
      className="outlook"
    >
      <div className="row wrap">
        <strong className="up row">
          <TrendingUp />
          {o.direction}
        </strong>
        <small className="end">{o.confidence}% confidence</small>
      </div>
      <p>{o.summary}</p>
      <div className="levels">
        NIFTY 50{" "}
        <span>
          Support <b>{num(o.support)}</b>
        </span>
        <span>
          Resistance <b>{num(o.resistance)}</b>
        </span>
      </div>
    </Panel>
  );
}
function Gauge({ n }: { n: number }) {
  return (
    <Panel title="Market sentiment" icon={<Activity />} className="sentiment">
      <div className="gauge">
        <svg viewBox="0 0 240 128" role="img" aria-label={n + " out of 100"}>
          {["#ef4444", "#f58a42", "#f5bf42", "#7bc76d", "#10b981"].map(
            (color, i) => (
              <path
                key={i}
                d="M 16 115 A 104 104 0 0 1 224 115"
                pathLength={100}
                fill="none"
                stroke={color}
                strokeWidth={14}
                strokeDasharray="19 100"
                strokeDashoffset={-i * 20}
              />
            ),
          )}
          <circle
            cx="16"
            cy="115"
            r="8"
            fill="#111827"
            stroke="white"
            strokeWidth="3"
            transform={"rotate(" + n * 1.8 + " 120 115)"}
          />
        </svg>
        <strong>{n}</strong>
        <b className="up">Bullish</b>
        <small>Bearish</small>
        <small>Bullish</small>
      </div>
    </Panel>
  );
}
export function Watch({ desk }: { desk: Desk }) {
  return (
    <Panel
      title="Watchlist"
      icon={<Star />}
      action={
        <Link href="/markets" className="more">
          <Plus /> Add
        </Link>
      }
    >
      {desk.watch.length ? (
        <Quotes
          items={desk.data.instruments.filter((a) =>
            desk.watch.includes(a.symbol),
          )}
          desk={desk}
          stars
        />
      ) : (
        <Empty>
          <Jump to="markets">Add instruments</Jump>
        </Empty>
      )}
    </Panel>
  );
}
export function Events({ rows }: { rows: string[][] }) {
  return (
    <>
      {rows.map(([day, t, c, event, impact, forecast]) => (
        <div className="entry" key={event}>
          <small>
            {day} · {t} IST · {c}
          </small>
          <span className={impact === "High" ? "down" : "amber"}>{impact}</span>
          <strong>{event}</strong>
          <small>Est. {forecast}</small>
        </div>
      ))}
      {!rows.length && <Empty />}
    </>
  );
}
export function Stories({ rows }: { rows: string[][] }) {
  return (
    <>
      {rows.map(([t, tag, title, body]) => (
        <details key={title}>
          <summary>
            <small>
              {t} IST · {tag}
            </small>
            {title}
          </summary>
          <p>{body}</p>
        </details>
      ))}
      {!rows.length && <Empty />}
    </>
  );
}
export function Risks({ rows }: { rows: string[][] }) {
  return (
    <>
      {rows.map(([region, risk, sector, body]) => (
        <div className="entry" key={region}>
          <strong>{region}</strong>
          <span
            className={
              risk === "High" ? "down" : risk === "Low" ? "up" : "amber"
            }
          >
            {risk}
          </span>
          <p>
            {sector} · {body}
          </p>
        </div>
      ))}
      {!rows.length && <Empty />}
    </>
  );
}
export function Result({ desk }: { desk: Desk }) {
  const rows = desk.data.history,
    correct = rows.filter(
      (r) => r.change > 0 === (r.direction === "Bullish"),
    ).length;
  return (
    <div className="result">
      <strong>{(correct / rows.length) * 100}%</strong>
      <p>
        {correct} of {rows.length} directions correct · 1 session
      </p>
      <div className="row">
        {rows.map((r) => (
          <i
            key={r.symbol}
            title={r.symbol}
            style={{
              background:
                r.change > 0 === (r.direction === "Bullish")
                  ? "var(--green)"
                  : "var(--red)",
            }}
          />
        ))}
      </div>
    </div>
  );
}
export function Dashboard({ desk }: { desk: Desk }) {
  const d = desk.data,
    stocks = ranked(d.instruments);
  const sectors = Array.from(new Set(stocks.map((a) => a.sector)))
    .map((name) => {
      const group = stocks.filter((a) => a.sector === name);
      return {
        name,
        value: group.reduce((s, a) => s + a.change, 0) / group.length,
      };
    })
    .sort((a, b) => b.value - a.value);
  return (
    <div className="stack">
      <div className="heroGrid">
        <PriceChart desk={desk} />
        <div className="stack">
          <Outlook desk={desk} />
          <Gauge n={d.outlook.sentiment} />
        </div>
      </div>
      <div className="grid3">
        <Watch desk={desk} />
        <Panel title="Global markets" icon={<Globe2 />} link="global">
          <Quotes
            desk={desk}
            items={d.instruments
              .filter((a) => a.group === "Global")
              .slice(0, 5)}
          />
        </Panel>
        <Panel title="Sector heatmap" icon={<Grid2X2 />} link="screener">
          <div className="heat">
            {sectors.map((s) => (
              <Link
                href={"/screener?sector=" + s.name}
                key={s.name}
                style={{
                  background:
                    (s.value > 0 ? "rgba(16,185,129," : "rgba(239,68,68,") +
                    (0.17 + Math.abs(s.value) * 0.32) +
                    ")",
                }}
              >
                {s.name}
                <b>
                  {s.value > 0 ? "+" : ""}
                  {s.value.toFixed(2)}%
                </b>
              </Link>
            ))}
          </div>
        </Panel>
        {[true, false].map((up) => (
          <Panel
            key={String(up)}
            title={"Top " + (up ? "bullish" : "bearish") + " opportunities"}
            icon={
              up ? (
                <TrendingUp className="up" />
              ) : (
                <TrendingDown className="down" />
              )
            }
            link="predictions"
          >
            {stocks
              .filter((a) => a.score > 0 === up)
              .slice(0, 4)
              .map((a) => (
                <div className="quote" key={a.symbol}>
                  <button onClick={() => desk.open(a.symbol)}>
                    {a.symbol}
                  </button>
                  <Delta n={a.change} />
                  <small>{Math.abs(a.score)}% confidence</small>
                </div>
              ))}
          </Panel>
        ))}
        <Panel title="Breaking news" icon={<Newspaper />} link="news">
          <Stories rows={d.news.slice(0, 3)} />
        </Panel>
        <Panel
          title="Geopolitical risk"
          icon={<ShieldAlert />}
          link="geopolitics"
        >
          <Risks rows={d.risks} />
        </Panel>
        <Panel
          title="Economic calendar"
          icon={<CalendarDays />}
          link="calendar"
        >
          <Events rows={d.calendar.slice(0, 3)} />
        </Panel>
        <Panel title="Institutional activity" icon={<Landmark />}>
          <Flows data={d} />
        </Panel>
        <Panel
          className="performance"
          title="Prediction performance"
          icon={<Target />}
          link="history"
        >
          <Result desk={desk} />
        </Panel>
      </div>
    </div>
  );
}
