export const routes = {
  dashboard: "Dashboard",
  markets: "Markets",
  predictions: "AI Predictions",
  decisions: "AI Decisions",
  screener: "Stock Screener",
  metals: "Gold and Silver",
  global: "Global Markets",
  geopolitics: "Geopolitical Intelligence",
  news: "News",
  calendar: "Economic Calendar",
  technical: "Technical Analysis",
  fundamental: "Fundamental Analysis",
  portfolio: "Portfolio",
  paper: "Paper Trading",
  backtesting: "Backtesting",
  assistant: "TradeVision Copilot",
  history: "Prediction History",
  alerts: "Alerts",
  settings: "Settings",
};
export type Page = keyof typeof routes;
export const pages = Object.keys(routes) as Page[];
export const url = (key: Page) => (key === "dashboard" ? "/" : "/" + key);

const independent = [
  { name: "Market explorer", href: "/explore", keywords: "year chart csv candles drawdown history" },
  { name: "Compare markets", href: "/compare", keywords: "benchmark beta correlation relative performance" },
  { name: "Options chain", href: "/options", keywords: "derivatives oi open interest pcr put call" },
  { name: "Institutional flows", href: "/flows", keywords: "fii dii foreign domestic net buying" },
  { name: "Stored market data", href: "/data", keywords: "coverage indicators data source" },
];

const keywords: Partial<Record<Page,string>> = {
  calendar: "scheduled release macro announcement timezone revisions",
  news: "compare publishers sentiment story",
  geopolitics: "geopolitical risk events exposures",
  portfolio: "stress test allocation concentration",
  paper: "journal orders simulation",
  backtesting: "replay leaderboard accuracy",
  assistant: "copilot",
  screener: "sector stocks",
};

export function findPages(query: string) {
  const normalized = query.toLowerCase().trim();
  if (!normalized) return independent;
  const words = normalized.split(/\s+/);
  return [...independent, ...pages.map(page => ({
    name: routes[page], href: url(page), keywords: page + " " + (keywords[page] ?? ""),
  }))].filter(item => {
    const text = (item.name + " " + item.keywords).toLowerCase();
    return words.every(word => text.includes(word));
  }).sort((a,b) => Number(b.name.toLowerCase().startsWith(normalized)) -
    Number(a.name.toLowerCase().startsWith(normalized)));
}
