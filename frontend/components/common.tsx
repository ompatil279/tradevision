import { candles } from "@/lib/mock-data";
import Link from "next/link";
import { ArrowUpRight, ChevronRight, Inbox, Star } from "lucide-react";
import type { Instrument, Snapshot } from "@/lib/mock-data";
import { url, type Page } from "@/lib/routes";
import type { ReactNode } from "react";
export type Alert = { symbol: string; above: boolean; price: number };
export type Desk = {
  data: Snapshot;
  watch: string[];
  toggle: (symbol: string) => void;
  alerts: Alert[];
  setAlerts: (items: Alert[]) => void;
  open: (symbol: string) => void;
  symbol: string;
  light: boolean;
  theme: () => void;
  preview: (mode: string) => void;
};
export const num = (n: number) =>
  n.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
export const tone = (n: number) => (n > 0 ? "up" : n < 0 ? "down" : "muted");
export function Delta({ n }: { n: number }) {
  return (
    <span className={tone(n)}>
      {n > 0 ? "+" : ""}
      {n.toFixed(2)}%
    </span>
  );
}
export function Panel({
  title,
  children,
  action,
  link,
  icon,
  className = "",
}: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
  link?: Page;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <section className={"panel " + className}>
      <div className="panelHead">
        <h2>
          {icon}
          {title}
        </h2>
        {link ? (
          <Link className="more" href={url(link)}>
            View all <ChevronRight size={14} />
          </Link>
        ) : (
          action
        )}
      </div>
      {children}
    </section>
  );
}
export function Empty({
  children = "No matching results. Try another filter.",
}: {
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <Inbox />
      {children}
    </div>
  );
}
export function Select({
  label,
  value,
  items,
  onChange,
}: {
  label: string;
  value: string;
  items: string[];
  onChange: (s: string) => void;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {items.map((s) => (
        <option key={s}>{s}</option>
      ))}
    </select>
  );
}
export function Tabs({
  items,
  value,
  set,
}: {
  items: string[];
  value: string;
  set: (s: string) => void;
}) {
  return (
    <div className="tabs">
      {items.map((s) => (
        <button
          type="button"
          key={s}
          aria-pressed={value === s}
          onClick={() => set(s)}
        >
          {s}
        </button>
      ))}
    </div>
  );
}
export function Favorite({ desk, s }: { desk: Desk; s: string }) {
  const on = desk.watch.includes(s);
  return (
    <button
      aria-label={(on ? "Remove " : "Watch ") + s}
      aria-pressed={on}
      className={on ? "amber" : "muted"}
      onClick={() => desk.toggle(s)}
    >
      <Star size={16} fill={on ? "currentColor" : "none"} />
    </button>
  );
}
export function Spark({ item }: { item: Instrument }) {
  const values = candles(item, "1D", 34).map((b) => b.close);
  const max = Math.max(...values),
    range = max - Math.min(...values) || 1;
  const pts = values
    .map((v, i) => i * 3 + "," + (2 + (29 * (max - v)) / range).toFixed(1))
    .join(" ");
  return (
    <svg
      className={"spark " + tone(item.change)}
      viewBox="0 0 100 34"
      aria-hidden="true"
    >
      <polygon
        points={"0,34 " + pts + " 99,34"}
        fill="currentColor"
        opacity=".09"
      />
      <polyline
        points={pts}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
    </svg>
  );
}
export function Quotes({
  items,
  desk,
  stars = false,
}: {
  items: Instrument[];
  desk: Desk;
  stars?: boolean;
}) {
  return items.length ? (
    <div>
      {items.map((a) => (
        <div key={a.symbol} className="quote">
          {stars && <Favorite s={a.symbol} desk={desk} />}
          <button onClick={() => desk.open(a.symbol)}>{a.symbol}</button>
          <Spark item={a} />
          <span>{num(a.price)}</span>
          <Delta n={a.change} />
        </div>
      ))}
    </div>
  ) : (
    <Empty />
  );
}
export function Jump({ to, children }: { to: Page; children: ReactNode }) {
  return (
    <Link className="more" href={url(to)}>
      {children}
      <ArrowUpRight size={15} />
    </Link>
  );
}
