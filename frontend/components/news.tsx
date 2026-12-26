"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowUpRight,
  Radio,
  RefreshCw,
  ChevronDown,
  Landmark,
} from "lucide-react";
import { Panel, Empty, Select, tone } from "./common";
import { api } from "@/lib/api";
import { coverageSummary, recentReports, compareReports } from "@/lib/news-review";
import "./news.css";

type Story = {
  id: number;
  title: string;
  source: string;
  url: string;
  category: string;
  feed: string;
  summary: string | null;
  excerpt: string;
  published_at: string | null;
  available_at: string;
  observed_at: string;
  sentiment: string;
  score: number;
  decayed_score: number;
  source_reliability: number;
  relevance: number;
  impact: string;
  conflicts: number[];
  cluster: number;
  reports: number;
  important: boolean;
  breaking: boolean;
  companies: string[];
  countries: string[];
  commodities: string[];
  sectors: string[];
  assets: Record<string, number>;
  method: string;
};
type Group = { name: string; score: number | null; count: number };
type Point = { at: string; score: number | null; count: number };
type Data = {
  stories: Story[];
  companies: Group[];
  sectors: Group[];
  commodities: Group[];
  instruments: Group[];
  trend: Point[];
  topics: [string, number][];
  events: number;
  as_of: string;
};
const date = (s: string) =>
  new Date(s).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }) + " IST";
function Score({ n }: { n: number | null }) {
  return (
    <b className={tone(n ?? 0)}>
      {n === null ? "—" : (n > 0 ? "+" : "") + n.toFixed(2)}
    </b>
  );
}
function Trend({ points, stories }: { points: Point[]; stories: Story[] }) {
  const [hover, read] = useState(14);
  const selected = points[hover];
  return (
    <Panel
      icon={<Activity />}
      title="Market sentiment"
      action={<Score n={points[14].score} />}
    >
      <div className="newsDistribution">
        {["Positive", "Neutral", "Negative", "Uncertain"].map((label, i) => {
          const count = stories.filter((s) =>
            s.sentiment.toLowerCase().endsWith(label.toLowerCase()),
          ).length;
          return (
            <div key={label}>
              <span>{label}</span>
              <div>
                <i
                  style={{
                    width: (100 * count) / stories.length + "%",
                    background: [
                      "var(--green)",
                      "var(--blue)",
                      "var(--red)",
                      "var(--amber)",
                    ][i],
                  }}
                />
              </div>
              <span>{count}</span>
            </div>
          );
        })}
      </div>
      <div className="newsChart" onMouseLeave={() => read(14)}>
        {points.map((p, i) => (
          <button
            key={i}
            aria-label={date(p.at) + " score " + (p.score ?? "unavailable")}
            onFocus={() => read(i)}
            onMouseEnter={() => read(i)}
            onClick={() => read(i)}
            aria-pressed={hover === i}
          >
            {p.score !== null && (
              <i
                style={{
                  bottom: Math.min(50, 50 + p.score * 50) + "%",
                  height: Math.abs(p.score) * 50 + "%",
                  background:
                    p.score > 0
                      ? "var(--green)"
                      : p.score < 0
                        ? "var(--red)"
                        : "var(--sub)",
                }}
              />
            )}
          </button>
        ))}
      </div>
      <div className="row wrap">
        <small>{date(selected.at)}</small>
        <Score n={selected.score} />
        <small>{selected.count} reports</small>
      </div>
      <small>
        Trailing 24 hours · 12-hour steps · −1 to +1. Gaps indicate insufficient
        evidence.
      </small>
    </Panel>
  );
}
function Source({ s }: { s: Story }) {
  return (
    <a
      className="more"
      href={s.url}
      target="_blank"
      rel="noopener noreferrer nofollow"
    >
      {s.source}
      <ArrowUpRight size={14} />
    </a>
  );
}
function Article({
  s,
  data,
  openCluster,
  onCompare,
  pinned,
}: {
  s: Story;
  data: Data;
  openCluster: (id: number) => void;
  onCompare: (ids: number[]) => void;
  pinned: number[];
}) {
  const related = data.stories.filter((x) => s.conflicts.includes(x.id));
  return (
    <article className="newsArticle">
      <div className="row wrap">
        {s.breaking && <strong className="newsFlag">Breaking</strong>}
        <Source s={s} />
        <small>
          {s.published_at ? "" : "Indexed "}
          {date(s.observed_at)}
        </small>
        <span className={tone(s.score)}>{s.sentiment}</span>
      </div>
      <h3>{s.title}</h3>
      {s.summary ? (
        <blockquote>
          <small>FinBERT extract</small> {s.summary}
        </blockquote>
      ) : (
        <small>
          {s.excerpt
            ? s.excerpt.length <= 140
              ? "Source excerpt · " + s.excerpt
              : "Source excerpt in evidence"
            : "Headline only"}
        </small>
      )}
      <div className="row wrap newsMeta">
        <span>{s.category}</span>
        <button className="chip" aria-pressed={pinned.includes(s.id)}
          disabled={pinned.length >= 2 && !pinned.includes(s.id)}
          onClick={() => onCompare(pinned.includes(s.id)
            ? pinned.filter(id => id !== s.id) : [...pinned, s.id])}>
          {pinned.includes(s.id) ? "Remove from comparison" : "Compare"}
        </button>
        <small>{s.impact} potential impact</small>
        {s.reports > 1 && (
          <button className="more" onClick={() => openCluster(s.cluster)}>
            {s.reports} related reports
          </button>
        )}
        {related.length > 0 && (
          <strong className="newsFlag">Possible conflict</strong>
        )}
      </div>
      <details>
        <summary>
          Evidence and analysis <ChevronDown size={14} />
        </summary>
        <small>
          First seen {date(s.available_at)} · {s.feed.toUpperCase()} ·{" "}
          {s.method}
        </small>
        {s.excerpt && <p>{s.excerpt}</p>}
        <div className="row wrap">
          Score <Score n={s.score} /> Decayed <Score n={s.decayed_score} /> ·
          Relevance {s.relevance.toFixed(2)} · Source weight{" "}
          {s.source_reliability.toFixed(2)}
        </div>
        <p>
          Countries · {s.countries.join(", ") || "—"}
          <br />
          Sectors · {s.sectors.join(", ") || "—"}
        </p>
        {Object.entries(s.assets).map(([name, v]) => (
          <div className="row wrap" key={name}>
            {name} <Score n={v} />
          </div>
        ))}
        {related.map((r) => (
          <p key={r.id}>
            Check against <Source s={r} /> · {r.title}{" "}
            <button className="more" onClick={() => onCompare([s.id, r.id])}>Compare this pair</button>
          </p>
        ))}
      </details>
    </article>
  );
}
function useNews() {
  return useQuery({
    queryKey: ["news-intelligence"],
    queryFn: () => api<Data>("news/intelligence"),
    refetchInterval: 60000,
    retry: 1,
  });
}
export function NewsPreview() {
  const { data, isError } = useNews();
  if (!data)
    return (
      <small>
        {isError ? "News service unavailable" : "Checking for reports…"}
      </small>
    );
  if (!data.stories.length)
    return <small>No stored reports from the last eight days.</small>;
  return (
    <>
      {data.stories.slice(0, 3).map((s) => (
        <details key={s.id}>
          <summary>
            <small>
              {s.breaking ? "Breaking · " : ""}
              {s.source} · {s.published_at ? "" : "Indexed "}
              {date(s.observed_at)}
            </small>
            {s.title}
          </summary>
          {s.summary && <p>{s.summary}</p>}
          <Source s={s} />
        </details>
      ))}
    </>
  );
}
export default function News() {
  const [pinned, pin] = useState<number[]>([]);
  const [query, search] = useState(""),
    [hours, setHours] = useState(192),
    [sentiment, setSentiment] = useState(""),
    [category, setCategory] = useState("All categories"),
    [source, setSource] = useState("All sources"),
    [mode, change] = useState("Latest"),
    [cluster, open] = useState<number | null>(null),
    [limit, more] = useState(20);
  const result = useNews();
  const data = result.data;
  const reset = () => {
    search("");
    setHours(192);
    setSentiment("");
    setCategory("All categories");
    setSource("All sources");
    change("Latest");
    open(null);
    more(20);
  };
  const filter = (name: string) => {
    reset();
    search(name);
  };
  if (!data)
    return (
      <div className="panel newsRoom" role="status">
        {result.isError ? "News service unavailable" : "Loading news…"}{" "}
        <button onClick={() => result.refetch()}>Retry</button>
      </div>
    );
  const rows = recentReports(data.stories, data.as_of, hours, sentiment).filter(
    (s) =>
      (cluster === null || s.cluster === cluster) &&
      (category === "All categories" || category === s.category) &&
      (source === "All sources" || source === s.source) &&
      (mode === "Latest" ||
        (mode === "Important" && s.important) ||
        (mode === "Breaking" && s.breaking) ||
        (mode === "Conflicts" && s.conflicts.length)) &&
      [
        s.title,
        s.excerpt,
        s.source,
        s.category,
        s.sentiment,
        ...Object.keys(s.assets),
        ...s.sectors,
        ...s.companies,
        ...s.countries,
        ...s.commodities,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const groups = (title: string, items: Group[]) => (
    <Panel title={title}>
      {items.length === 0 && <small>No mentions in this window.</small>}
      <div className="newsGroups">
        {items.map((g) => (
          <button key={g.name} onClick={() => filter(g.name)}>
            <span>
              {g.name} <small>· {g.count}</small>
            </span>
            <Score n={g.score} />
          </button>
        ))}
      </div>
    </Panel>
  );
  const latest = data.stories[0];
  const chosen = pinned.flatMap(id => data.stories.find(s => s.id === id) ?? []);
  const active = chosen.map(story => story.id);
  function showComparison(ids: number[]) {
    pin(ids);
    if (ids.length === 2) {
      requestAnimationFrame(() => document.getElementById("story-comparison")?.focus());
    }
  }
  return (
    <div className="stack newsRoom">
      <div className="row wrap">
        <span className="badge">Stored news</span>
        <small>
          {data.stories.length} reports · {data.events} events · Checked{" "}
          {date(data.as_of)}
        </small>
        <button
          aria-label="Refresh news"
          className="end"
          disabled={result.isFetching}
          onClick={() => result.refetch()}
        >
          <RefreshCw size={16} />
        </button>
      </div>
      {result.isError && (
        <div role="alert">
          Refresh failed. Showing the last successful response.
        </div>
      )}
      {latest &&
        Date.parse(data.as_of) - Date.parse(latest.observed_at) > 86400000 && (
          <div className="notice">Latest publication is over 24 hours old.</div>
        )}
      {!latest ? (
        <Panel title="No recent news" icon={<Radio />}>
          <p>
            No stored reports in the past eight days. Start the news worker and
            refresh once collection finishes.
          </p>
          <code>docker compose --profile news up -d --build news</code>
        </Panel>
      ) : (
        <>
          {pinned.length > 0 && (
            <section className="panel newsCompare" id="story-comparison" tabIndex={-1} aria-label="Report comparison">
              <div className="row wrap">
                <h2>Compare reports · {chosen.length}/2</h2>
                <button className="more end" onClick={() => pin([])}>Clear comparison</button>
              </div>
              {pinned.length > chosen.length && <p role="status">A selected report left the current feed.</p>}
              {chosen.length < 2 && <p>Choose another report in the feed. Selections survive filter changes until you leave this page.</p>}
              <div className="newsPair">
                {chosen.map(story => (
                  <div key={story.id}>
                    <div className="row wrap">
                      <Source s={story} />
                      <button className="more end" onClick={() => pin(active.filter(id => id !== story.id))}>Remove</button>
                    </div>
                    <h3>{story.title}</h3>
                    <small>{story.published_at ? "Published" : "Indexed"} {date(story.observed_at)} · First seen {date(story.available_at)}</small>
                    <p>{story.sentiment} <Score n={story.score} /> · {story.impact} potential impact</p>
                    <small>{story.method} · Evidence weight {story.source_reliability.toFixed(2)}</small>
                  </div>
                ))}
              </div>
              {chosen.length === 2 && <PairEvidence first={chosen[0]} second={chosen[1]} />}
            </section>
          )}
          <div className="newsLayout">
            <div className="stack">
              <Panel
                title="News feed"
                icon={<Radio />}
                action={<small>{rows.length} matching</small>}
              >
                <div className="row wrap newsTools">
                  {["Latest", "Important", "Breaking", "Conflicts"].map((m) => (
                    <button
                      key={m}
                      aria-pressed={m === mode}
                      onClick={() => {
                        change(m);
                        open(null);
                      }}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                <div className="row wrap filters">
                  <input
                    aria-label="Search news"
                    placeholder="Company, sector, topic…"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                  <Select
                    label="Category"
                    value={category}
                    items={[
                      "All categories",
                      ...new Set(data.stories.map((s) => s.category)),
                    ]}
                    onChange={setCategory}
                  />
                  <Select
                    label="Publisher"
                    value={source}
                    items={[
                      "All sources",
                      ...new Set(data.stories.map((s) => s.source)),
                    ]}
                    onChange={setSource}
                  />
                  <button className="more" onClick={reset}>
                    {cluster ? "Exit event" : "Reset"}
                  </button>
                </div>
                <div className="newsWindow">
                  <label>Report window
                    <select value={hours} onChange={e => setHours(Number(e.target.value))}>
                      <option value="6">Past 6 hours</option>
                      <option value="24">Past day</option>
                      <option value="72">Past 3 days</option>
                      <option value="192">All 8 days</option>
                    </select>
                  </label>
                  <label>Sentiment
                    <select value={sentiment} onChange={e => setSentiment(e.target.value)}>
                      <option value="">All sentiment</option>
                      {["Positive", "Neutral", "Negative", "Uncertain"].map(v => <option key={v}>{v}</option>)}
                    </select>
                  </label>
                </div>
                <div className="newsCoverage" role="status">
                  {coverageSummary(rows).map(([name, count]) => (
                    <div key={name}><b>{count}</b><small>{name}</small></div>
                  ))}
                </div>
                <small>Matching reports as of {date(data.as_of)}. Flagged events have a possible conflict with another report. Overview charts cover all reports.</small>
                {!rows.length && <Empty>No matching reports.</Empty>}
                {rows.slice(0, limit).map((s) => (
                  <Article
                    s={s}
                    data={data}
                    key={s.id}
                    onCompare={showComparison}
                    pinned={active}
                    openCluster={(id) => {
                      reset();
                      open(id);
                    }}
                  />
                ))}
                {limit < rows.length && (
                  <button className="more" onClick={() => more(limit + 20)}>
                    Load more
                  </button>
                )}
              </Panel>
            </div>
            <div className="stack">
              <Trend points={data.trend} stories={data.stories} />
              <Panel
                title="Trending topics"
                action={<small>24h · events</small>}
              >
                <div className="row wrap">
                  {data.topics.map(([name, count]) => (
                    <button
                      className="chip"
                      key={name}
                      onClick={() => filter(name)}
                    >
                      {name} <small>{count}</small>
                    </button>
                  ))}
                  {!data.topics.length && <small>No recent topics.</small>}
                </div>
              </Panel>
              <Panel title="Important announcements" icon={<Landmark />}>
                {data.stories
                  .filter((s) => s.important)
                  .slice(0, 3)
                  .map((s) => (
                    <button
                      className="newsHighlight"
                      key={s.id}
                      onClick={() => {
                        reset();
                        open(s.cluster);
                      }}
                    >
                      {s.title}
                    </button>
                  ))}
                {!data.stories.some((s) => s.important) && (
                  <small>None in this window.</small>
                )}
              </Panel>
              {groups("Company sentiment", data.companies)}
              {data.instruments.length > 0 &&
                groups("Fund sentiment", data.instruments)}
              {groups("Sector sentiment", data.sectors)}
              {groups("Commodity sentiment", data.commodities)}
              <small>
                Overview covers all reports in the last eight days, up to 500.
                Scores use a 24-hour half-life. Source weights and impact are
                heuristics. Verify flagged disagreements at the original links.
              </small>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function PairEvidence({ first, second }: { first: Story; second: Story }) {
  const pair = compareReports(first, second);
  return (
    <>
      <div className="row wrap">
        <b>{pair.sameEvent ? "Same event cluster" : "Separate event clusters"}</b>
        <span>{pair.samePublisher ? "Same publisher" : "Different publishers"}</span>
        {pair.flagged && <b className="amber">Possible conflict · Check both originals</b>}
      </div>
      {pair.shared.length > 0 ? (
        <div className="scroll">
          <table>
            <thead><tr><th>Shared asset</th><th>First score</th><th>Second score</th></tr></thead>
            <tbody>{pair.shared.map(item => (
              <tr key={item.name}>
                <td>{item.name}</td>
                <td><Score n={item.first} /></td>
                <td><Score n={item.second} /></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      ) : <small>No common asset tags.</small>}
      <small>Scores reflect text sentiment. Different publishers may rely on the same underlying source.</small>
    </>
  );
}
