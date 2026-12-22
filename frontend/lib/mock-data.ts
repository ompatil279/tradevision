// Fixed, synthetic snapshot. No prices, news or signals originate from a feed.
export type Instrument = {
  symbol: string;
  name: string;
  price: number;
  change: number;
  group: string;
  sector: string;
  pe: number;
  roe: number;
  score: number;
  unit: string;
};
function asset(
  symbol: string,
  name: string,
  price: number,
  change: number,
  group = "India",
  sector = "",
  pe = 0,
  roe = 0,
  score = 0,
  unit = "points",
): Instrument {
  return { symbol, name, price, change, group, sector, pe, roe, score, unit };
}
const stocks: [
  string,
  string,
  number,
  number,
  string,
  number,
  number,
  number,
][] = [
  ["RELIANCE", "Reliance Industries", 1462.35, 1.24, "Energy", 24.5, 12.6, 82],
  ["HDFCBANK", "HDFC Bank", 982.5, 0.87, "Banking", 19, 16.2, 76],
  ["INFY", "Infosys", 1604.85, -0.64, "IT", 23.5, 29, -74],
  ["TCS", "Tata Consultancy", 3480.25, 0.56, "IT", 25, 48, 66],
  ["ICICIBANK", "ICICI Bank", 1352.1, 1.72, "Banking", 21, 17.8, 88],
  ["TATAMOTORS", "Tata Motors", 702.5, -1.21, "Auto", 12, 21, -81],
  ["SUNPHARMA", "Sun Pharma", 1692.4, 1.08, "Pharma", 34, 15, 71],
  ["ITC", "ITC", 415.55, -0.93, "FMCG", 26, 25, -79],
  ["SBIN", "State Bank of India", 852.4, 1.4, "Banking", 11, 16, 84],
  ["HINDALCO", "Hindalco", 665.2, -0.54, "Metals", 18, 13, -68],
  ["DLF", "DLF", 790.8, 0.32, "Realty", 42, 10, 61],
  ["NTPC", "NTPC", 334.7, -1.42, "Energy", 14, 11, -83],
];
const instruments = [
  asset("NIFTY 50", "NSE India", 24857.65, 0.86),
  asset("SENSEX", "BSE India", 81432.21, 0.73),
  asset("BANK NIFTY", "NSE Bank", 53216.4, 1.12),
  asset("GOLD", "Gold", 96840, 0.48, "Metals", "", 0, 0, 0, "₹ / 10 g"),
  asset("SILVER", "Silver", 108250, -0.62, "Metals", "", 0, 0, 0, "₹ / kg"),
  asset("USD/INR", "US Dollar", 85.64, -0.14, "FX", "", 0, 0, 0, "₹ / USD"),
  asset("S&P 500", "United States", 6042.18, 0.42, "Global"),
  asset("NASDAQ", "United States", 19796.66, 0.68, "Global"),
  asset("FTSE 100", "United Kingdom", 8725.6, -0.26, "Global"),
  asset("NIKKEI 225", "Japan", 38942.1, 1.08, "Global"),
  asset("DAX", "Germany", 23765.4, -0.35, "Global"),
  asset("HANG SENG", "Hong Kong", 23948.6, 0.52, "Global"),
  ...stocks.map(([s, n, p, c, sector, pe, roe, score]) =>
    asset(s, n, p, c, "Stocks", sector, pe, roe, score, "₹"),
  ),
];
const news = [
  [
    "09:45",
    "India",
    "Private banks lead the opening rally",
    "ICICI Bank and SBI lead the sample banking basket as credit growth expectations improve.",
  ],
  [
    "09:28",
    "Commodities",
    "Gold advances as bond yields ease",
    "Lower yields support the simulated bullion move while industrial demand weighs on silver.",
  ],
  [
    "09:10",
    "Global",
    "Asian shares rise ahead of US inflation data",
    "The Nikkei leads regional gains. The next US reading could change interest rate expectations.",
  ],
  [
    "08:50",
    "India",
    "IT exporters face pressure from a firmer rupee",
    "A lower dollar conversion rate reduces the rupee value of export revenue in this scenario.",
  ],
  [
    "08:15",
    "Global",
    "Shipping delays raise energy supply concerns",
    "Higher freight costs could pressure margins for companies dependent on imported fuel.",
  ],
];
const risks = [
  [
    "Red Sea shipping",
    "High",
    "Energy",
    "Longer transit times increase oil freight costs.",
  ],
  [
    "US–China trade",
    "Moderate",
    "IT",
    "Export restrictions affect technology supply chains.",
  ],
  [
    "European gas supply",
    "Low",
    "Metals",
    "Storage buffers reduce the risk of factory interruptions.",
  ],
];
const calendar = [
  ["18 Jun", "10:30", "India", "RBI policy minutes", "High", "—"],
  ["18 Jun", "17:00", "UK", "Bank rate decision", "High", "4.25%"],
  ["18 Jun", "18:00", "US", "Initial jobless claims", "Medium", "235K"],
  ["19 Jun", "08:00", "Japan", "Consumer inflation", "High", "2.8%"],
  ["19 Jun", "17:30", "India", "FX reserves", "Low", "$685B"],
];
const flows = [
  ["12 Jun", -840, 1310],
  ["15 Jun", 620, 845],
  ["16 Jun", 1400, -360],
  ["17 Jun", -510, 960],
  ["18 Jun", 2180, 1420],
] as const;
const outlook = {
  direction: "Moderately bullish",
  confidence: 78,
  sentiment: 72,
  summary:
    "Banking strength and foreign inflows support the index. Weakness in IT and metals limits the upside.",
  support: 24650,
  resistance: 25000,
};
const snapshot = {
  asOf: "18 Jun 2026 · 10:00 IST",
  instruments,
  news,
  risks,
  calendar,
  flows,
  outlook,
  watch: ["RELIANCE", "HDFCBANK", "INFY", "TCS", "ICICIBANK"],
  holdings: [
    ["RELIANCE", 15, 1380],
    ["TCS", 8, 3590],
    ["SBIN", 30, 805],
  ] as [string, number, number][],
  history: stocks.slice(0, 8).map(([symbol, , , change, , , , score], i) => ({
    symbol,
    date: "17 Jun",
    direction:
      (i === 2 || i === 4 ? -score : score) > 0 ? "Bullish" : "Bearish",
    change,
  })),
  capital: 1000000,
};
export type Snapshot = typeof snapshot;
export async function loadSnapshot(): Promise<Snapshot> {
  return snapshot;
}
export const periods = ["5m", "15m", "1H", "1D", "1W"];
export function candles(item: Instrument, period: string, count = 100) {
  let seed =
    135 +
    instruments.findIndex((a) => a.symbol === item.symbol) * 37 +
    periods.indexOf(period) * 81;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  const step = [300, 900, 3600, 86400, 604800][periods.indexOf(period)];
  let t = Date.UTC(2026, 5, 18, 4, 30) / 1000;
  let close = item.price;
  const unit =
    close * [0.0005, 0.0009, 0.0014, 0.0024, 0.005][periods.indexOf(period)];
  const bars = [];
  for (let i = 0; i < count; i++) {
    const date = new Date(t * 1000);
    if (step === 86400 && [0, 6].includes(date.getUTCDay())) {
      t -= step;
      i--;
      continue;
    }
    const open =
      period === "1D" && i === 0
        ? item.price / (1 + item.change / 100)
        : close -
          unit *
            ((rand() - 0.49) * 4 +
              Math.sin(i * 0.31) * 0.85 +
              item.change * 0.16);
    bars.push({
      time: t,
      open,
      high: Math.max(open, close) + rand() * unit * 1.45,
      low: Math.min(open, close) - rand() * unit * 1.45,
      close,
      volume: Math.floor(100000 + rand() ** 2 * 900000),
    });
    close = open;
    t -= step;
  }
  return bars.reverse();
}
