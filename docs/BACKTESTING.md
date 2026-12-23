# Stage 12 · Replaying and evaluating forecasts

## Quick start

From the project root, initialize the local environment and start the normal services.

```sh
python backend/init_env.py
docker compose up -d --build --wait
```

Import licensed daily [NSE](MARKET_DATA.md) or [metal spot](METALS.md) archives and configure MARKET_HOLIDAYS. Use at least 1,200 consecutive eligible sessions for the shortest runs and more history for evaluation. Additional data gaps, low class counts and 21-day labels can raise the requirement. See [Stage 11](PREDICTIONS.md) for eligible assets, return units, first-vintage rules, assumptions and extra features. Use real release times. Imported provider availability is an assertion by the data supplier. This code cannot verify it independently.

Run an expanding replay and a rolling replay. Each job evaluates all Step 11 algorithms for one asset and horizon.

```sh
docker compose run --rm --build --entrypoint python trainer -m machine_learning.backtest --asset "NIFTY 50" --horizon 1
docker compose run --rm --entrypoint python trainer -m machine_learning.backtest --asset GOLD --horizon 5 --window 750
```

Add --source to pin a provider. Without an execution file, the job reports forecast errors only. An insufficient archive stops the job without a result. To include strategy simulation, save an authorised file as imports/execution.jsonl, readable by container UID 10001. Run from a POSIX shell.

```sh
docker compose run --rm --entrypoint python -v "$PWD/imports:/inputs:ro" trainer -m machine_learning.backtest --asset INFY --horizon 3 --tape /inputs/execution.jsonl
```

Open [Backtesting](http://127.0.0.1:3000/backtesting) and refresh after a worker finishes. Choose an archived instrument and run, then select a model, period, dates and strategy. Apply strategy recomputes metrics from archived forecasts. The validation badge always refers to the fixed ensemble protocol for that exact archive. Prior runs remain visible. Demo is separate.

## Information boundaries

- Reuse Stage 11 price, technical, macro, news, company and event features at the knowledge timestamp. News requires publication and ingestion by the cutoff. Exclude incomplete price paths and known split or bonus gaps. Model targets are raw price returns. Portfolio returns use the tradable instrument and include the cash adjustments supplied below.
- Sort mature origins. Use 55% for initial history, then three expanding walk-forward assessments beginning at 55%, 65% and 75%. The last 15% is reserved for one frozen-fit holdout. A positive --window limits fit history to the latest N mature origins, minimum 600. Earlier outcomes must be available strictly before the next boundary. Purge labels reaching across a fold boundary. This applies both to training and scoring.
- Each fit repeats Stage 11 tuning inside its own history, with training-only preprocessing, three inner folds, calibration and a conservative unused final 15% of inner history. The assessed period never changes fitted parameters. Daily features and conditional variance can update from observed prices. Dated filters require both origin and outcome inside the selected range.
- Snapshot hashes cover the feature digest, predictions, outcomes, split metadata, strategy inputs and decision. Each replay is retrospective. PostgreSQL blocks UPDATE, DELETE and TRUNCATE on predictions and model_versions. Corrections require a new version. Outcomes remain separate from issued forecasts. Database owners can remove triggers, so maintain independent backups and restrict database privileges.
- [Prediction History](http://127.0.0.1:3000/history) shows original eligible Stage 11 reports with publication time and version. The original 96-hour freshness rule is applied at issuance. Historical reconstructions cannot be mistaken for these reports. A rerun on a longer series may reuse dates. Once viewed, those dates cannot count as independent future evidence.

## Execution file

Supply one JSON object per session in chronological order for the selected instrument, including nonmember dates. Cover every expected weekday after the first forecast through the final outcome, excluding configured closures. Use IST session dates for NSE and UTC for metals. No live brokerage, constituent or tax feed ships with this module.

| Fields | Required meaning |
|---|---|
| day, instrument | ISO date and stable tradable instrument identifier. Use a suitable investible proxy for an index or metal. |
| known_at, open_at, close_at | Offset-aware timestamps. known_at attests when membership, contract choice, terms, previous volume and actions were known, at or before the open. Prices become observable at their own events. |
| open, close | Positive unadjusted prices in a consistent account currency per unit. |
| member | Boolean historical eligibility for that date. Supply the constituent history for the relevant index. For a standalone instrument use its eligibility for trading. Exclusion forces exit. This handles individual histories, without reconstructing a multi-stock index or sourcing delisted constituents. |
| lot, prior_volume | Units per lot and previous available session volume in units. Zero volume prevents entry. |
| split, dividend | Optional units per old unit and cash per old unit at the effective open. Defaults are 1 and 0. Credit cash on the supplied date. Avoid double adjustments. |
| contract, old_open, old_volume | Supply the active expiry identifier for futures. When switching contracts supply the outgoing contract's open and prior volume. Price the two legs separately. |
| brokerage_bps, brokerage_cap | Brokerage per side on turnover, with an optional currency cap per order. |
| charges_bps, buy_tax_bps, sell_tax_bps, service_tax_pct | Effective exchange and other proportional charges, buy and sell transaction taxes including applicable duties, and tax percentage on brokerage plus charges. Supply the actual dated jurisdiction and product schedule. Rates in basis points divide by 10,000. Percentage rates divide by 100. No personal income tax, minimum fee, withholding or special settlement rules are inferred. |

### Execution convention

Long or cash, one position, no leverage. Enter at the first eligible open strictly after a signal. Point models require the minimum forecast return. Probability models require bullish as the most likely class and the confidence cutoff. The ensemble requires both. Hold h open-to-open sessions, allowing re-entry on exit. Reserve sufficient sessions to close inside the range. A final forced exit closes the matched buy-and-hold benchmark. Cash earns zero.

Size in whole lots against capital and prior-volume participation. Charge slippage on both sides. Include sale volume in the same-open participation budget. Reject results on infeasible exits, missing roll information or within-fold signal gaps. The simulator credits split and dividend adjustments before marking at the open. Fully funded futures use unit-equivalent prices, lots and two charged roll legs. The user supplies the ex-ante roll schedule. Margin calls, leverage, financing, market depth, intraday paths and overnight contracts crossing the date boundary are outside this implementation.

## Metrics and decision

- Random walk, historical mean, momentum, linear regression, Random Forest, XGBoost, LightGBM, CatBoost and the ensemble report percent-return MAE and RMSE. Logistic regression, class prior and the calibrated ensemble report multiclass Brier and top-label calibration in ten confidence bins. Report GARCH or fallback volatility errors against trailing scaled volatility and realized volatility, plus interval coverage.
- Direction uses the Step 11 neutral band for point estimates and argmax for probabilities. Precision, recall and F1 average over three classes, with zero for undefined classes. Failures show the 25 largest absolute errors among wrong directions, ranked by absolute realized move for classification-only models.
- Bull and bear start at ±5% over 20 sessions. Other trend readings are sideways. Crash means a daily log return at most −5% or 20-session return at most −15%. High volatility means 20-session daily standard deviation of at least 2 percentage points. Other tags use a geopolitical index of at least 50, a nonzero RBI or Fed policy change, a known election event in the 30-day event window or Indian or US CPI inflation of at least 5%. These are research definitions. Conditions can overlap. Missing event coverage does not establish calm conditions.
- Equity includes open P&L and costs. Compute peak drawdown from initial capital, geometric monthly returns, annualized Sharpe and Sortino using 252 sessions, zero risk-free rate and downside RMS. CAGR uses a 252-session year and requires a year of observations. Profit factor is gross winning net trade P&L divided by absolute losing net trade P&L. Undefined ratios are blank. Trades include fees, cash adjustments and roll effects.
- Frozen defaults are 1,000,000 capital, 80% allocation, 0.25% minimum return, 50% minimum confidence, 1% participation and 5 bps slippage per side. Validation requires every gate below on the unchanged holdout.

| Gate | Requirement |
|---|---|
| Evidence | At least 252 scored origins, complete execution and 30 closed trades |
| Forecasts | Lower RMSE than each of four return baselines, lower Brier than both probability baselines |
| Uncertainty | Weighted absolute calibration gap ≤5 percentage points and interval coverage between 70% and 90% inclusive |
| Economics | Positive net return above the matched benchmark, Sharpe above 1 and maximum drawdown no worse than 20% |

These engineering thresholds were chosen for this project. Historical validation applies to a single archived ensemble. It does not promote issued forecasts, certify predictive skill or establish profitability. Overlapping outcomes remain dependent even with purged splits. Independent prospective evaluation is still required.
