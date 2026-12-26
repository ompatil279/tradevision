# Financial news intelligence

## Start the collector

From an existing checkout on main, start Docker and run these commands in the repository root.

```sh
git pull --ff-only
python backend/init_env.py
docker compose --profile news up -d --build --wait
docker compose logs --tail=30 news
```

Open [News](http://127.0.0.1:3000/news). The worker waits for the migrated API, loads a pinned quantized [FinBERT conversion](https://huggingface.co/Xenova/finbert) of [ProsusAI/finbert](https://huggingface.co/ProsusAI/finbert), then collects immediately. First startup downloads about 112 MB from Hugging Face. Compose readiness covers the web and API. Check worker logs for completed imports. Collection repeats 1,800 seconds after a pass finishes, with a 900-second minimum. The browser rechecks local storage every minute. Refreshing the dashboard never requests publisher pages.

To run one pass without the background worker, start the ordinary Compose stack and use the following command. A nonzero exit signals at least one failed source. Successful imports remain committed.

```sh
docker compose up -d --build --wait
docker compose exec backend python -m backend.news --feeds rbi fed ecb
```

To change sources, edit the existing .env and rerun the profile startup command. Keep the database password unchanged. Use a space-separated list, e.g. `NEWS_FEEDS=rbi fed ecb sec bse msft nvidia`. Set `NEWS_INTERVAL` in seconds. Stop polling with `docker compose --profile news stop news`. Use `docker compose --profile news down` to stop the full stack while keeping PostgreSQL data.

## Source coverage

Use only the feeds allowed for your account and purpose. Check retention, attribution, model and distribution rights before commercial use. Keep this local instance private. The collector stores feed text and links. It does not retrieve linked pages, PDF contents or paywalled text.

| Name | Source and scope |
|---|---|
| rbi | [RBI press releases](https://www.rbi.org.in/pressreleases_rss.xml), enabled by default |
| fed | [Federal Reserve announcements](https://www.federalreserve.gov/feeds/press_all.xml), enabled by default |
| ecb | [European Central Bank](https://www.ecb.europa.eu/rss/press.html), enabled by default |
| sec | [US SEC government releases](https://www.sec.gov/news/pressreleases.rss) |
| bse | [BSE corporate disclosures](https://www.bseindia.com/data/xml/announcements.xml) including company filings, results and fund notices when present |
| msft | [Microsoft announcements](https://news.microsoft.com/feed/) including earnings. The feed returned historical items during verification. |
| nvidia | [NVIDIA newsroom](https://nvidianews.nvidia.com/releases.xml) |
| gdelt | [GDELT DOC](https://blog.gdeltproject.org/2017/06/20/gdelt-doc-2-0-api-debuts/) English India-related headlines and index times. Upstream HTTP 503 during verification. |
| finnhub | [General market news API](https://finnhub.io/docs/api/market-news). Set FINNHUB_API_KEY in .env with an entitled account. Tested with an HTTP fixture. |

The seven RSS feeds returned 113 items during development. These were checked in disposable storage and are not bundled with the software. A provider may return outdated items, limit its recent feed, throttle requests or change its format. A periodic poll cannot guarantee capture of every release. A rejected source is logged by name and error type, then retried on the next cycle. The worker does not log API credentials or external response bodies.

## Evidence and timestamps

The UI shows up to 500 items from the trailing eight days by publication time or GDELT index time. Each source name links to the original item. Expand Evidence and analysis for the plain-text excerpt, model version, entities, source weight, score, decay and a link to any conflicting report. A headline-only item has no generated summary. FinBERT ranks up to six complete candidate sentences by title overlap, financial topic matches and polarity. The extract is copied exactly from retained text. It cannot add facts from the link destination. The feed excerpt is limited to 1,600 characters. A classifier can still misinterpret an excerpt or omit context.

- published_at records the publisher timestamp where supplied. Offset-free RBI and BSE feed timestamps are interpreted in Asia/Kolkata. GDELT seendate is recorded as observed_at and published_at remains null. Invalid or future timestamps are skipped.
- available_at is the first successful observation by this collector. It is deliberately conservative for old articles. ingested_at records local persistence. Repeated polling preserves first availability. A changed title or excerpt at the same URL creates a new version. The SHA-256 identity covers the tracking-cleaned URL, title and excerpt. Matching same-source text within a day is also suppressed.
- External data never enters an instruction prompt. Only hard-coded endpoints are fetched. XML forbids DTDs, feeds are size limited, markup is stripped and React renders text. Only HTTP(S) links without embedded credentials are accepted. No tools are callable from the classifier. Follow original links with normal caution.
- The CPU model uses ONNX Runtime. Pinned file hashes are verified on load. For offline inference set FINBERT_DIR to a readable directory containing tokenizer.json and model_quantized.onnx from the revision in backend/news_nlp.py. The container cache lives in /tmp/finbert and is recreated when the container is replaced. Failure to load the model stops ingestion.

## Reading the analytics

- Three-class FinBERT probabilities produce a directional score of positive minus negative. Neutral winners score zero. A top probability below 0.55 or uncertainty language gives Uncertain. Directional magnitudes of at least 0.85 give Strong positive or Strong negative. The remaining directional labels are Positive and Negative. These describe language, not a return forecast.
- Named entity recognition uses a finite English alias dictionary, corporate suffixes and issuer metadata. Separate ETF names from companies. Where multiple assets occur, score the first matching clause for each. Sector and commodity associations are keyword heuristics. Unrecognized names and unsupported languages may be missed.
- Source weights are explicit priors. Official and exchange feeds get 0.95, issuer feeds 0.85, Finnhub 0.65 and GDELT 0.50. They measure the collection channel, not factual verification of a statement. Relevance starts at 0.20 and adds 0.25 each for event and asset matches and 0.15 each for sector and registered RSS source, capped at one. Routine NAV reports use 0.25. Potential impact equals relevance × source weight × (0.5 + 0.5 × absolute score). Moderate starts at 0.30 and High at 0.60. Important reports include high impact and selected official categories. Breaking requires an important report published within two hours with a known publication time.
- A 72-hour comparison window groups similar headlines by term overlap, asset and metric. Opposing directional language on a shared metric flags possible contradictions for review. Explicitly different quarters are separated. This heuristic cannot adjudicate facts. Trending topics count distinct recent clusters per topic over 24 hours.
- Aggregates average weighted scores and weights within each event before normalizing across events. Each weight is relevance × source weight × 2 raised to the power of negative age in days, giving a 24-hour half-life. Market and sector scores omit uncertain reports. Asset scores use the clause decision, including zero for uncertainty. The graph samples rolling 24-hour windows every 12 hours. First collection usually leaves historical gaps, because downloaded articles were unavailable to this installation earlier. All overview panels use the full response. Filters narrow the feed.

## Verification

Use the [API testing procedure](API.md) for a disposable PostgreSQL and Redis instance. To include actual model inference, run `TV_TEST_DB=1 TV_TEST_FINBERT=1 sh scripts/check_database.sh` with test dependencies on a POSIX host. Run `python scripts/browser_check.py` against the production frontend with Playwright Chromium. Fixture text is confined to tests. Coverage includes malformed feeds, URL and XML rejection, isolated source failures, scoring and asset attribution, event conflicts, first-seen replay, GDELT timing, duplicate ingestion, extract grounding and the local HTTP report. The three real-model smoke examples verify inference plumbing. They do not establish accuracy on Indian market news.

## Compare coverage and conflicting reports

The News feed filters the stored response by report age, sentiment, publisher, category and search terms. Search includes asset tags. Age is measured from the response cutoff using the published time or, if missing, the indexed time. The selected age limit excludes the exact lower boundary. Strong positive and negative labels count in their respective sentiment groups.

The coverage cards count matching reports, distinct event clusters, publishers and clusters with at least one flagged report. A flagged report can refer to a second source outside your current filters. The overview charts continue to use the whole returned window.

Use **Compare** on two reports or expand **Evidence and analysis** and choose **Compare this pair**. Review the original links, first-seen times and common asset scores. Two publishers may have used the same source. A conflict flag calls for review and does not establish which claim is correct. Changing filters preserves the pair until you leave the page. A feed refresh can remove old reports from view.
