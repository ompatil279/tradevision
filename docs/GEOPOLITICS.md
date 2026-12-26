# Geopolitical intelligence

## Run locally

From an existing main checkout with Docker running, use the following commands.

```sh
git pull --ff-only
python backend/init_env.py
docker compose --profile geo up -d --build --wait
docker compose logs --tail=30 geo news
```

For standalone PostgreSQL, install the pgvector package on the server. The migration role must be allowed to create the vector extension unless an administrator has already enabled it. Downgrade retains the shared extension.

Open [Geopolitical Intelligence](http://127.0.0.1:3000/geopolitics). The geo profile starts the news and geopolitical workers. The first run needs internet access to download about 23 MB of MiniLM files and about 112 MB for FinBERT. Checksums and revisions are pinned. The web health check can finish before the first collection. Inspect the logs for inserted counts. The dashboard polls local storage once a minute. The geo worker checks every 15 minutes after each pass. News has its own schedule. To stop without dropping data, run `docker compose --profile geo down`.

For a single pass on the ordinary stack, use `docker compose exec backend python -m backend.geo_ingest --usgs --register`. Omitting both flags scans only existing dated news. The dashboard has no fallback events. The separate example assistant remains synthetic.

## Evidence sources

- [Step 7 news](NEWS.md) supplies headlines, excerpts, existing clusters, source weights and previously flagged contradictions. The first matching English category rule wins. Index-only reports without a publisher time are excluded. Publication proxies for event time when the onset is unknown. Availability uses first local collection.
- [USGS](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php) supplies the significant earthquake feed for the past month. The observation is origin time. The version timestamp is the USGS update. Local collection determines availability. A revised report keeps the same episode. Magnitude below 6 scores 2, then 6, 7 and 8 increase the score to 3, 4 and 5 respectively. Magnitude alone cannot establish damage or economic loss.
- The [US Federal Register](https://www.federalregister.gov/api/v1/documents.json) searches the latest 50 documents each for tariffs and sanctions. Relevant notices are indexed by document number. Only the publication day is provided. The last microsecond of that New York day is used as a conservative date boundary for observation, publication and vendor availability. UTC can show the following day. This reconstructs a public archive and does not assert when a rule took effect, when markets first anticipated it, or when a local installation downloaded it. Post-publication changes to undated abstracts cannot be reconstructed.
- Reviewed JSON Lines imports support other countries, pre-event expectations and historical archives. Use permitted sources with verifiable timestamps and rights to store excerpts. Ingestion time always records the local write. Historical replay assumes the supplied availability is correct. Do not use retrospective descriptions to simulate prior knowledge.

These feeds cover a subset of global events. Collection errors, missing evidence and geographic or language bias matter. The map plots approximate country centres from countryinfo with a few additional coordinates. Detected country names can include mentions outside the main event. Some countries and offshore locations may be unresolved.

### Archive contract

Save one JSON object per line under the ignored imports directory. The following table describes fields accepted by backend.geo_ingest.Evidence. No mock records are shipped.

| Field | Meaning |
|---|---|
| title, source, url | Retrieved title, source identifier and original HTTP(S) link |
| observed_at, published_at, available_at | ISO 8601 with offsets, ordered and no later than now |
| category | Exact label from the table below |
| reliability | Evidence weight from 0 to 1, assigned by the archive reviewer |
| excerpt | Optional verbatim source text, up to 1,600 characters |
| countries | Optional list using names in backend.geo_features.centres() |
| episode | Optional stable string shared by revisions or related reports |
| severity | Optional reviewed integer from 1 through 5 |
| expectation | Optional object with text, url and available_at strictly before observed_at |

```sh
docker compose cp ./imports/events.jsonl backend:/tmp/events.jsonl
docker compose exec backend python -m backend.geo_ingest --file /tmp/events.jsonl
```

The URL, title, excerpt and publication timestamp identify an immutable observation. Repeating it adds nothing. Publish a new version with a later timestamp and the same episode for corrections. The latest published version known at each cutoff represents its episode in the index.

## Classification and interpretation

| Category | Baseline severity | Review horizon |
|---|---:|---|
| Military conflict | 5 | Days to months |
| International tensions | 3 | Days to weeks |
| Trade war | 4 | Months |
| Tariffs | 3 | Weeks to months |
| Sanctions | 3 | Months |
| Election | 2 | Days to weeks |
| Political instability | 4 | Weeks to months |
| Oil production | 3 | Weeks to months |
| Shipping disruption | 4 | Days to weeks |
| Supply chain | 3 | Weeks |
| Banking crisis | 5 | Days to months |
| Natural disaster | 3 | Days to months |
| Pandemic | 4 | Months |
| Government policy | 2 | Weeks to quarters |
| Trade agreement | 2 | Months to years |

Explicit worsening or easing language adjusts the baseline by +1 or −1 within 1–5. Mixed or hedged language gives Unclear. Administrative sanctions updates can score 1 and tariff reviews 2. Explicit severity overrides take precedence. Duration, named sectors, Indian stock screens and commodities come from scenario rules in backend/geo_features.py. These are hypotheses for investigation. The page distinguishes company mentions from suggested exposures. No asset receives an assumed return sign.

The CPU [MiniLM sentence encoder](https://huggingface.co/Xenova/all-MiniLM-L6-v2) mean-pools token outputs, then normalizes a 384-dimensional vector. Up to five candidate sentences are ranked by cosine to the title. A sentence needs at least 0.35 to be quoted. The final normalized representation combines the title with the selected sentence or up to 500 characters of available context. The explanation uses extracted text, conditional channel rules, and a constrained description of the closest eligible comparison and observed statistics. No model has tool access or the ability to execute source instructions.

If an archived expectation is absent, the API searches previously available same-category events from the preceding 30 days with a different episode, a shared country and cosine of at least 0.65. It checks up to ten nearest headlines explicitly describing market, analyst, trader, economist or investor expectations. The result is a sourced statement, not a verified consensus. Otherwise the dashboard reports missing evidence.

## Monitoring index

The current observation and each of the previous 29 daily cutoffs use a trailing 30-day window. Only already observable, published and available evidence enters a cutoff. An empty window gives null.

1. The source weight is 0.95 for USGS and Federal Register, the Step 7 channel weight for news or a reviewed archive weight. Multiply by 0.65 for hedging and by 0.5 for prior contradiction flags on news.
2. Event contribution is `severity / 5 × evidence weight × phase multiplier × 2^(−age in days / 7)`. Phase multipliers are 1.30 for escalation, 0.55 for easing and 1 otherwise. Age starts at observation.
3. Keep the maximum per category, country set and UTC date. Sum within category to get S. Each category contributes `S / (1 + S / 2)` to T. This limits the influence of a prolific source covering a single theme.
4. The index is `100 × (1 − exp(−T / 5))`. Recompute using only events mentioning each country for its local score. Map colours change at 15 and 40. This heuristic is sensitive to feed coverage. It has no calibrated probability interpretation.
5. On-screen alerts require escalation within 72 hours, severity at least 3 and evidence weight at least 0.60. No external notifications or trades are sent.

## Similar events and return study

The query retrieves up to 300 nearest pgvector cosine neighbours with earlier observation and availability, excluding the selected episode. It keeps one qualifying representative per episode and the same encoder version. Similarity equals

```text
0.55 × cosine clipped to [0,1]
+ 0.20 × same category
+ 0.10 × country intersection / union (zero if both unknown)
+ 0.10 × (1 − absolute severity difference / 4)
+ 0.05 × same phase
```

Require at least 0.60 overall and 0.35 cosine. Display but exclude different categories, opposing phases, delays over 24 hours, weights below 0.50 and near-repeats of the selected event above 0.96 cosine within 72 hours. In descending similarity order suppress additional events with the same country list within 72 hours of a retained match. For each asset and horizon independently, skip windows overlapping a higher-ranked retained window. An endpoint may be reused as a baseline.

### Prices and benchmarks

Import authorised daily candles with actual close timestamps via [Stage 4](MARKET_DATA.md), or exact positive scalar observations via [Stage 6](GLOBAL.md). Do not supply an arbitrary midnight label for a close. Simulated providers, retrieval-only observations and missing benchmark data cannot fill gaps. Choose consistent price bases, currency and commodity roll conventions. The engine uses the first available close per local day and the longest eligible series without splicing providers. Exact scalar observations use UTC dates except NIFTY in India. For each exchange configure MARKET_HOLIDAYS to avoid mistaking closed weekdays for missing data.

| Requested symbol | Benchmark |
|---|---|
| NIFTY | NIFTY 500 |
| BANK NIFTY, SENSEX, relevant NIFTY sector indices | NIFTY on identical close timestamps |
| GOLD, SILVER, BRENT, USD/INR | Same asset's geometric drift over 60 preceding sessions |

BRENT represents crude oil. Sector mappings, symbol aliases and accepted keys are in backend/geo_study.py. Returns are unadjusted price changes with no trading costs. The baseline is the last close before the event, known strictly before it. Count 1, 3, 7, 30 and 90 observed trading closes at or after the event. Reject a missing intervening weekday outside configured holidays or long gaps. The window includes some pre-event trading when news arrives intraday.

Raw return is `100 × (end / baseline − 1)`. Drift is `100 × ((baseline / close_60_sessions_earlier)^(h / 60) − 1)`. Subtract the benchmark return for excess percentage points. A missing benchmark leaves the raw return intact. Historical results include only prices known strictly before the selected event. Realised mode separately uses closes known before the requested report cutoff. These never enter the selected event's historical statistics.

Every cell reports independent sample counts, median, interquartile range for at least two observations and a deterministic 95% percentile bootstrap interval for the median from 2,000 resamples when n ≥ 5. Only seven-session excess intervals excluding zero surface in the automated findings. The cutoff guards against very small samples. It does not control multiple testing, common shocks, dependent events or selection bias. No causal inference or out-of-sample predictive validity is claimed.

## Verification

Use a disposable database and Redis with [test dependencies](API.md). Run `TV_TEST_MINILM=1 TV_TEST_FINBERT=1 TV_TEST_DB=1 sh scripts/check_database.sh` on a POSIX host to include real ONNX inference. Run `python scripts/browser_check.py` with Playwright Chromium against a production frontend. The real public-source exercise used disposable data. Controlled price fixtures verify the calculations independently of market access. Missing live price panels remain empty.

## Investigate potential exposures

Choose a country, category and minimum severity. Search terms can match different fields in one event, including source, ticker, company, commodity, sector, location and transmission channel. All search terms must match. Escalation alerts and disputed-only filters can be combined. The alert button shows the total for the full window. The event count shows your selection.

Use **Potential exposures** to inspect sector, stock or commodity tags. The bars show the fraction of filtered events carrying each tag. An event counts once per tag and may have several tags. Choose a tag to narrow the monitor, then choose it again to remove that restriction. The country map and global index retain their original scope. These tags describe possible channels of exposure and provide no estimate of price direction or magnitude.
