# Market data runbook

Start the stack first. All imports are explicit and run inside the API container. No automatic downloads occur at startup. Open [Stored market data](http://127.0.0.1:3000/data) from Markets or Technical Analysis. Separate sources stay separate even for the same ticker. There are no generated substitute prices.

## Public reference series

```sh
docker compose exec backend python -m backend.ingest frankfurter --start 2025-01-02 --end 2025-01-03
docker compose exec backend python -m backend.ingest treasury --start 2025-01-02 --end 2025-01-03
```

The [Frankfurter API](https://frankfurter.dev/currencies/inr/) supplies a USD/INR reference rate. The [Treasury feed](https://home.treasury.gov/interest-rates-data-csv-archive/) supplies 2, 5, 10 and 30 year par yields. These are economic indicators, not tradable OHLC bars. Their date is stored at midnight UTC as a date label. When exact release time is absent we use retrieval as a conservative upper bound for publication and availability. Never treat these retrieval timestamps as historical release times. Recheck upstream permissions before redistribution.

## Candle inputs

One file per instrument and timeframe. Use exchange-qualified symbols, timestamped at bar close. CSV columns are observed_at,published_at,available_at,open,high,low,close,volume,adjusted_close. Supply ISO 8601 offsets. Volume and adjusted_close can be blank. Optional corporate actions use kind,amount,effective_at,observed_at,published_at,available_at with split ratios or cash dividends. Provide a unique source identifier for each feed and mode.

```sh
docker compose cp imports/prices.csv backend:/tmp/prices.csv
docker compose exec backend python -m backend.ingest csv --file /tmp/prices.csv --source licensed-eod --symbol "NIFTY 50" --exchange NSE --kind index --timeframe 1d --mode eod
```

Use --actions /tmp/actions.csv for separately copied actions. Modes are eod, delayed, live and simulated, describing the input only. Imports are snapshots. No streaming price entitlement is implied. Use --mode simulated for test files. Never enter client credentials in a CSV or commit licensed files.

| Intended universe | Input |
|---|---|
| NIFTY 50, BANK NIFTY, India VIX, NSE constituents, SENSEX and BSE stocks | Authorized CSV or Kite historical token for each exchange instrument. Supply actual historical constituent lists for historical membership. |
| Gold, silver and crude oil | Authorized CSV. Separate MCX contracts by expiry and distinguish INR contracts from XAU/USD, XAG/USD and USD crude. |
| Global indices, DXY, foreign equities and FX | Authorized CSV. Set --currency, --exchange and --timezone to the actual venue. Use distinct IDs for spot, future and index. |
| USD/INR and US yields | Keyless reference commands above. |

Supported candle intervals are 1m, 5m, 15m, 30m, 1h and 1d. Weekly and monthly series aggregate completed calendar periods from daily data. Query /api/v1/market/coverage and /api/v1/market/series with asset_id, source, timeframe, as_of, limit and basis. Raw quotes are preserved. Adjusted OHLC scales prices by the supplied adjusted-close / close ratio, leaving reported volume unchanged. No adjustment is guessed. Keep revised adjustment factors under new availability timestamps.

For [Kite](https://kite.trade/docs/connect/v3/historical/) set KITE_API_KEY and KITE_ACCESS_TOKEN in .env then recreate the backend. Use an entitled instrument token from the exchange instrument master. Run the CSV command with kite instead of csv and --token INTEGER instead of --file and --source. The adapter handles standard NSE/BSE cash sessions. Check special sessions separately. --fallback-file and --source name an explicitly authorized CSV fallback on transport/HTTP failure. No automatic symbol substitution. Credentials and broker coverage were unavailable for a live broker test.

## Quality and limitations

Default requested range is 15 years. Actual coverage depends on source history. Imports re-read five days of overlap after the watermark. Use --full with --start and --end to check older corrections. Provider mode is fixed per source. Imports are transactional and serialized. Duplicate values are skipped. Conflicting revisions at identical availability are rejected. A later publication may supersede an earlier value. Queries select the last revision known at the cutoff.

Requests retry transport errors, 429 and server errors with exponential delay. Kite pages are spaced at least 550 ms apart. Gaps estimate missing weekdays on daily data and skipped intervals within a day on intraday data. Set MARKET_HOLIDAYS to JSON mapping exchange codes to arrays of ISO dates from approved calendars. No bundled holiday file, early-close schedule or guaranteed halt detection. Session status estimates standard NSE/BSE hours only. Staleness thresholds are 3 intraday intervals, 96 hours daily, 14 days weekly and 62 days monthly. Review warnings before analysis. Zero or negative prices are rejected, including historical negative futures settlements.

## Provider review · 22 December 2026

- [NSE](https://betanseapi.nseindia.com/static/nse-data-and-analytics/data-information-vending), [BSE](https://www.bseindia.com/downloads1/Information_Products_Pricing_Sheet.pdf) and [MCX](https://www.mcxindia.com/technology/datafeed) have distinct data products and contractual access. Confirm fees, history and redistribution for the specific product. No exchange scraping.
- [Alpha Vantage](https://www.alphavantage.co/premium/) advertises 25 standard requests per day. [Intraday and adjusted history](https://www.alphavantage.co/documentation/) have premium limitations. [Twelve Data](https://twelvedata.com/pricing) Basic lists 8 credits per minute and 800 daily for individual use. Neither free plan was assumed to cover these venues or public distribution.
- [FRED](https://fred.stlouisfed.org/docs/api/terms_of_use.html) requires key and underlying rights review. [World Bank](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation) is a macro alternative. [RBI](https://data.rbi.org.in/) can be checked for Indian release data. Yahoo Finance automation is excluded pending explicit permission. Those are candidates only.
