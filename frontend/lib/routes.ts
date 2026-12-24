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
