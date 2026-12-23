# Step 13 · AI Decisions

## Start and refresh

From the repository root run the following commands.

```sh
python backend/init_env.py
docker compose up -d --build --wait
```

Open [AI Decisions](http://127.0.0.1:3000/decisions). Choose an instrument and a horizon of 1, 3, 5 or 21 trading sessions. Open any finding to see its timestamp, source references, uncertainty, direction and limitations. Used shows the anchor, accepted corroboration, diagnostics and risk checks. Other shows context, grouped evidence and exclusions.

[Stage 12](BACKTESTING.md) explains prices, holidays and the execution file. After importing permissioned histories, rerun the worker. Older snapshots lack the frozen forecast and cannot authorize a setup. This example uses a POSIX shell and an INFY execution file under imports.

```sh
docker compose run --rm --build --entrypoint python -v "$PWD/imports:/inputs:ro" trainer -m machine_learning.backtest --asset INFY --horizon 3 --tape /inputs/execution.jsonl
```

Without --tape the replay can produce specialist context but cannot pass execution checks. Without a replay the API can display descriptive observations. Refreshing the dashboard reads the local database and rechecks vetoes. It does not download prices or retrain anything. Regenerate the archive after each close or corrected input.

## Evidence and responsibilities

| Agent | Inputs and role |
|---|---|
| Market Data | Daily log return and five-session change, price basis, dated provider and close freshness |
| Technical Analysis | Trend relative to the moving average, RSI, 20-session return and realized daily volatility |
| Fundamental Analysis | Published profit growth, revenue growth and ROE from comparable statements |
| News Sentiment | Company and market scores from clustered news with publication and ingestion times |
| Geopolitical | Time-decayed risk from distinct event episodes and the current stress regime |
| Macroeconomic | Inflation, policy, real yields, USD, INR, equity and volatility context |
| Institutional Activity | FII and DII net activity from the point-in-time global tape |
| Commodity Intelligence | Eligible bullion factors, supply, demand, inventory, crude and metal changes |
| Quantitative Prediction | Calibrated direction, expected return, neutral band, volatility and quantiles from the same fit used in the final Stage 12 fold |
| Historical Similarity | Mature holdout cases matching the dominant class, 20-session trend and high-volatility flag |
| Risk Management | Adverse interval, comparable outcomes, event proximity, regime and reward relative to risk |
| Master Decision | Eligibility, independent corroboration, conflicting directions, vetoes, classification and optional paper levels |

These are deterministic research components using fitted ML outputs. No language model generates prices, scores or summaries. External articles contribute structured fields only. All decisions are read-only.

## How evidence qualifies

1. Replay the Stage 11 features with their as-of timestamps. The Step 13 replay filters news and geopolitical evidence below 0.60 source reliability. News requires publication no later than availability. The API applies source-specific age limits, including three days for news, seven for geopolitical evidence and 400 since publication for eligible annual filings. Missing data is excluded. Upstream vendor and filing timestamps must be independently audited.
2. At each origin compute deviations using up to 60 prior feature rows, with 20 required. Within each development fold take non-overlapping forward windows. Measure Spearman rank correlation with the realized forward return. Require at least 15 usable pairs in each fold. Choose the candidate with the largest absolute first-fold association among available fields. Its sign must persist in both subsequent folds. Counts of matched and contrary moves use only those two confirmation folds.
3. The minimum absolute correlation across the folds measures stability. Below 0.10, or for current absolute deviations under 0.25 standard deviations, show context only. An inverse historical association reverses the inferred direction. Do not assign agent voting weights. Correlation and observed agreement do not demonstrate causation or incremental profit.
4. Order candidates by stability. Retain one representative when market and technical data share the price series, absolute pairwise rank correlation reaches 0.75, or joint history cannot establish separation. This is a redundancy screen, not proof of independence. The ensemble may already use those inputs. Specialists only corroborate or veto and never change calibrated probabilities.
5. The latest eligible tv12 archive is selected by observation time and record ID. A separate Stage 11 forecast cannot inherit its status. Only an archive with all ten fixed checks passed stores the frozen forecast. The holdout is excluded from feature selection and training. It is used for the predeclared gates and descriptive comparable-case checks. Reusing it for these checks means that it cannot also establish the performance of the new decision policy.
6. Reject an expired snapshot, missing provider price, corrected close or newer daily bar. Expiry is the earlier of the next expected session close and 96 hours. Configure exchange holidays. Source cutoffs are close-based. Newly ingested news after a close is outside that snapshot. Calendar vetoes use the latest known schedules through the horizon. Empty calendar coverage is disclosed.

## Classifications and risk policy

Insufficient data means the current fit is unavailable or lacks corroboration. Neutral represents an eligible sideways anchor. No trade indicates a veto such as a conflicting retained signal, a scheduled release within 24 hours, crash, crisis, a directional probability below 50%, insufficient comparable outcomes or a poor risk profile.

Directional cases require at least ten non-overlapping comparable outcomes ending before the current origin, a matching median sign, and at least one agreeing independent group. Bullish and Bearish can become Strong bullish or Strong bearish with two or more groups, at least two-thirds class probability, no known scheduled event in the window and no high-volatility flag. These are explicit research thresholds. Their usefulness requires prospective testing.

The close is the reference for all prices. The stop distance is the larger of the neutral band and forecast volatility. The signed expected move must exceed that distance and fall within the predicted return interval. Block if the adverse interval excursion exceeds twice the expected move. The entry zone extends from the close toward the forecast by at most one neutral band or half the excess reward over risk, whichever is smaller. The exit zone spans the expected price and favorable interval bound. Risk to reward uses the reference close. The interval targets 80% coverage. A stop breach, range break, superseding evidence or expiry invalidates the setup.

Comparable outcomes are gross directional price changes. The Stage 12 strategy was long or cash. Bearish scenarios have no short-execution validation. No generated level, entry policy or stop has separately passed a trading backtest. Costs, gaps and fills can change outcomes. No broker requests, account changes or automatic paper orders are made.
