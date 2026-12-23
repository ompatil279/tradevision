# Gold and silver research

Open [Gold and Silver](http://127.0.0.1:3000/metals) after running these commands from the repository root. Python 3 and Docker Compose are required. Initialisation preserves an existing .env.

```sh
git pull --ff-only
python backend/init_env.py
docker compose up -d --build --wait
docker compose exec backend python -m backend.metal_data public
```

Public imports run on demand. Refresh rereads PostgreSQL. It never contacts providers directly. Each source commits independently. Check the console for unavailable sources and retry an individual feed by replacing `public` with its name. To collect news and global events, start the optional workers with `docker compose --profile geo up -d --build --wait`. See [news](NEWS.md) and [events](GEOPOLITICS.md) for model requirements.

| Feed | Use and limitations |
|---|---|
| GOLD, SILVER | [Gold API](https://gold-api.com/) indicative XAU and XAG snapshots in USD per troy ounce with provider update times. Repeated imports build a snapshot history. |
| worldbank | [Pink Sheet](https://www.worldbank.org/en/research/commodity-markets) monthly averages. The first day identifies the month. |
| fx | [Frankfurter](https://frankfurter.dev/) latest USD/INR reference. Use the global importer for longer history. |
| INDPRO, GEPUCURRENT | FRED [US industrial production](https://fred.stlouisfed.org/series/INDPRO) and [global economic policy uncertainty](https://fred.stlouisfed.org/series/GEPUCURRENT). The latter is a policy uncertainty proxy. |
| fed, bls, real | [Global feeds](GLOBAL.md) for effective federal funds, target bounds, US inflation and Treasury real yields. |

Historical public downloads become available at retrieval. If original publication is unknown, retrieval provides an upper bound. Corrected values create new vintages. Never assign a revised observation to a historical forecast date just because its reference period is earlier. Check vendor terms before use or redistribution.

## Import authorised data

Run the catalog to check exact IDs and case-sensitive units. Place a CSV in the ignored imports directory. Use this header and one row per observation vintage. Blank instrument and expiry fields are allowed where specified below.

```csv
series,source,instrument,expiry,unit,value,observed_at,published_at,available_at
```

```sh
docker compose exec backend python -m backend.metal_data catalog
docker compose cp ./imports/metals.csv backend:/tmp/metals.csv
docker compose exec backend python -m backend.metal_data csv --file /tmp/metals.csv
```

Use ISO 8601 timestamps with offsets in chronological order. Attest the earliest documented vendor availability, or use actual receipt if unavailable. Ingestion is recorded separately. A conflicting vintage is rejected. Use stable provider names and a consistent period convention per series. Keep the display separator “ · ” out of identifiers.

| Series | Requirements |
|---|---|
| GOLD_SPOT, SILVER_SPOT | One international daily spot close per UTC trading date per provider, USD/troy oz. Supply the actual close timestamp. |
| GOLD_MONTHLY, SILVER_MONTHLY | Monthly averages, USD/troy oz, first day of each reference month in UTC. |
| GOLD_QUOTE, SILVER_QUOTE | Indicative snapshots in USD/troy oz. |
| GOLD_FUTURE, SILVER_FUTURE | International futures in USD/troy oz with contract ID and YYYY-MM-DD expiry. |
| GOLD_MCX, SILVER_MCX | MCX futures with contract ID and expiry. Use INR/10g for gold and INR/kg for silver. |
| GOLD_INDIA, SILVER_INDIA, GOLD_RETAIL, SILVER_RETAIL | Indian spot or physical retail using the same Indian units. Specify location, purity and quote basis in instrument. Leave expiry empty. |
| CENTRAL_BANK, ETF_FLOW, PHYSICAL, FESTIVAL, WEDDING | Gold net purchases, net ETF flows and Indian physical, festival and wedding demand in tonnes. These measures may overlap. |
| DUTY | Effective Indian gold import duty in percent. No assumed rate is added to the converted price. |
| SOLAR, ELECTRONICS, EV, MINING, INVENTORY, SUPPLY, DEMAND | Silver in million troy ounces (Moz). Use consistent frequencies and period dates. Balance equals reported total supply less total demand from the same source and date. Industrial uses are not added to totals. |

Use the [global CSV schema](GLOBAL.md) for DXY, USD/INR, REAL10Y, US10Y, EFFR, FEDLOW, FEDHIGH, USINF, ININF, INPMI, USPMI and CNPMI. Global GOLD and SILVER spot records must follow the same daily-close convention. Use one primary feed per driver. Charts split providers and contracts. Derived features prefer the provider with earliest known availability, breaking ties by name. The MCX feature selects the nearest unexpired reported contract within four days, with identity and expiry retained. No rolled series is constructed.

## Interpretation

- Drag chart handles to zoom. Historical volatility uses the sample deviation of consecutive log changes times the square root of 252 for 20 sessions or 12 for 12 monthly observations. Gaps suppress the estimate. Quote snapshots have no volatility estimate.
- Seasonal cells show percentage changes between consecutive monthly averages. Gold features use the median for the same calendar month from prior years available at the cutoff and include a count.
- Ratios divide gold by silver in matching USD units and basis on the same UTC date. Indicative quotes must also fall within one hour. A ratio of monthly averages differs from an average daily ratio.
- Converted reference equals USD per troy ounce × INR per USD × grams / 31.1034768. Use 10 g or 1,000 g. The dashboard matches the last FX observation on or before the international observation within four days, then compares local quotes on the same Indian date. These retrospective differences can reflect timing, purity, taxes and contract basis. They are not trading signals.
- For the last two matches, metal contribution uses the USD change at the initial FX rate. Currency contribution uses the FX change at the ending USD price. Both use the same mass conversion and sum to the INR change.
- Seven-day sentiment uses asset-tagged news with the existing cluster and time weights. Thirty-day global event risk measures context. Neither establishes causation. Empty inputs produce unavailable scores. Stale drivers remain dated on the dashboard and drop out of model features according to the catalog age limits in the code.

## Supervised exports

```sh
curl -f 'http://127.0.0.1:8000/api/v1/metals/dataset?metal=GOLD&horizon=5' -o gold-5d.json
```

Choose GOLD or SILVER and 1, 3, 5, 21 or 63 sessions for the next session, three sessions, week, month or quarter. These are trading-session approximations. Configure `MARKET_HOLIDAYS` in .env with a METALS array of ISO closure dates for the spot feed, then recreate the backend. Weekends are excluded. Unexplained missing weekdays invalidate windows.

Each source has its own samples. Freeze the first available close for each session, require endpoints within 24 hours of observation and construct features at the initial availability time. Return labels are 100 × (ending close / starting close − 1). Exclude target_at, label_available_at and realised_return_pct from feature matrices. Split chronologically and purge overlapping labels before evaluation. Missing features are null. Public monthly averages and snapshots alone produce an empty export with an explanation. No training, forecasts or validation claims are included.
