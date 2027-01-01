# Using the market explorer

Open [Market explorer](http://127.0.0.1:3000/explore) from the dashboard or Stored market data. You can run the frontend alone for local CSV work. Use the backend to browse stored prices.

## Check which years are available

1. Search for a symbol and confirm the selected exchange, instrument, source and mode. The explorer requests the latest 6,000 raw daily bars from one source. Stored sessions use the exchange timezone. Refresh checks the database again. Optionally check every 1, 5 or 15 minutes while this tab is visible. Scheduled checks pause in local CSV mode. These checks do not trigger ingestion or supply a live feed.
2. Each year button shows the number of available dates. A missing year means the current selection contains no observations for that year. A count does not guarantee every trading session is present.
3. Choose a year or enter an inclusive date range. The headline compares the first and last available closes within that window. Drawdown uses the highest close reached since the start of the window. Reset period restores all loaded dates.
4. Use the slider or arrow keys to select a session. The strip shows up to 20 candles ending on that session. Support and resistance require 20 earlier bars in the selected period. These descriptive pattern rules are separate from the technical page's indicator library.
5. Select a cell in the return calendar for exact comparison dates. The calendar always covers all loaded years and compares consecutive calendar months. Missing months are never filled. Raw prices can reflect corporate actions.

## Extend a local NIFTY archive

Select the archive and all additional authorised annual exports together in **Open daily CSVs locally**. For example, an archive ending in December 2025 requires a separate 2026 export to show 2026 observations. This preview keeps the files in browser memory. Reloading clears the preview. It does not import prices into PostgreSQL or feed model training.

- Use UTF-8 CSV with one record per line. Column names ignore case. Required columns are Date or observed_at, Open, High, Low and Close.
- Enter dates as 2026-01-02, 02 Jan 2026 or timestamps with an explicit timezone. Timestamped rows use the India calendar day. Local files should contain daily Indian sessions.
- For multiple files, provide the same instrument in Index Name, index or symbol. Check the currency, provider and adjustment basis yourself before combining files.
- Choose up to 30 files totalling 5 MB and at most 6,000 distinct sessions. Equal OHLC duplicates count once. Conflicting prices, invalid dates and inconsistent candles reject the selection. Correct the indicated row or use one consistent source.

## Other research views

- The dashboard breadth view ranks the demo snapshot or watchlist. Positive moves count as advances. Unchanged instruments stay in the denominator.
- Portfolio concentration uses marked holdings as a fraction of paper equity including cash. Select a tile to inspect the included names. The amount to lower stops ignores slippage, fees and gaps.
- In Backtesting, rank a single replay by accuracy, macro F1 or error metrics. Unavailable scores are excluded. Check sample sizes and dates before interpreting differences.

## Checks

With Node 24, run `node --test scripts/*.test.mjs` from the repository root. The frontend's `npm run check` includes these tests. Run `npm run build` from frontend for the production build.

## Institutional activity

Open [Institutional flows](http://127.0.0.1:3000/flows) or use Ctrl+K (⌘K on Mac) in the dashboard and search for FII. Use the arrow keys and Enter to open a result. The Explorer, Options and FII / DII pages share theme preferences with the dashboard.

Choose **Try demo** for a synthetic example or open an authorised CSV with one of these exact column orders.

```csv
date,fii_net,dii_net
2025-01-01,2.00,-1.00
```

```csv
date,fii_buy,fii_sell,dii_buy,dii_sell
2025-01-01,5.00,3.00,4.00,5.00
```

Both examples are synthetic and give the same ₹1 crore combined net purchase. Use unquoted YYYY-MM-DD dates and amounts in ₹ crore, up to two decimals. Enter purchases and sales as nonnegative values. Files stay in browser memory. Keep each file to 2 MB or less and at most 6,000 unique dates from the same market segment and source.

Select a month or trailing session count. Monthly tiles always use all supplied dates. The latest buying, selling or flat run counts consecutive rows in your selected window, so omitted dates can hide breaks in the sequence. The opposite-session filter changes only the daily table. It requires opposite nonzero signs. The combined net is the sum of the two groups and does not represent the entire market.

For browser regression checks, run `python scripts/browser_check.py` against a local production server on port 3000 with Playwright Chromium installed. The research checks use synthetic CSV files.

## Compare holding periods and recoveries

On /explore, choose a year or date range. The following checks apply to stored daily series and local CSVs. Both use only closes inside your selection.

- Holding period returns compares closes 1, 5, 21, 63 or 252 available bars apart. Rolling windows move one bar at a time and can share observations. Non-overlapping windows start at the first selected close and move forward by the chosen interval. Incomplete tails are omitted. A flat return counts in the denominator but is never positive. Historical frequencies do not predict future returns.
- Drawdown recovery starts at the last equal or higher closing peak. The lowest subsequent close before the first retest sets depth. A retest or higher close ends the decline. Elapsed bars measure the distance from peak to recovery or the end of the selected range. Sort by depth, duration or date. Select a decline to zoom the chart, then use Reset period to return to all dates.
- Export returns downloads all complete windows for the selected sampling mode. Export declines includes all episodes in the chosen sort order, including those beyond the five displayed. A blank recovery date means the series had yet to regain its peak by the selected cutoff. Each file includes the series label, source, currency when known and actual window dates. Downloads run locally.

A bar is an observation, so a missing date can change these statistics. Prices can reflect corporate actions. These calculations exclude costs and dividends paid separately.

## Compare markets

Open **Compare markets** from the dashboard, search for “beta”, or visit `/compare`.
The initial example uses synthetic daily bars. Choose **Open two CSVs** to replace
both inputs at once with local histories. Each file needs Date, Open, High, Low
and Close. Optional Symbol or Index Name identifies the instrument. Dates use
the same IST conversion and duplicate checks as Explorer. The combined limit
is 5 MB. Reloading clears the files.

Only dates present in both histories enter the analysis. The 21, 63 and 126
buttons count matched closes, including the first and last. Both lines start
at 100. The difference in cumulative returns is in percentage points. A win
means A returned more than B over the same interval. Swap the series to
change the benchmark. Use the slider or arrow keys to inspect a date.

Summary correlation is Pearson correlation of consecutive matched simple
returns. Beta divides their covariance by B's variance. Both use at least
three returns and show a dash for undefined ratios. Rolling correlation
uses only the trailing 5, 20 or 60 matched intervals. Exports contain the
selected dates, indexed levels and rolling correlation with blanks where
undefined. Check currency, corporate actions and exchange hours separately.
Shared dates can span gaps and do not imply simultaneous closes or causation.

Dashboard breadth uses demo instruments. 1D shows the snapshot change.
5D and 21D use synthetic close-to-close returns for that many intervals.
The selected horizon applies only to the breadth ring and movers.
