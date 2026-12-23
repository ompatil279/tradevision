# Experimental predictions · Stage 11

The registry starts empty. No bundled prices, LLM forecasts or generated samples enter the training command. The dashboard's Demo toggle is a separate UI example.

## Run locally

From the repository root, initialise the environment on first use and start the normal services.

```sh
python backend/init_env.py
docker compose up -d --build --wait
```

Import authorised [NSE daily bars](MARKET_DATA.md) or [daily metal spot closes](METALS.md). Supply accurate session closures in MARKET_HOLIDAYS for NSE and METALS before starting the worker. Retain publication and historical vendor availability times. Collect split and bonus records for equities. Then run the following commands.

```sh
docker compose run --rm --build trainer --asset "NIFTY 50"
docker compose run --rm trainer --asset "BANK NIFTY" --horizon 5
docker compose run --rm trainer --asset GOLD
docker compose run --rm trainer --asset SILVER
docker compose run --rm trainer --asset INFY --horizon 21
```

Open [AI Predictions](http://127.0.0.1:3000/predictions). The other initial NSE selections are RELIANCE, TCS, HDFCBANK and ICICIBANK. This fixed research universe has no automatic liquidity or historical constituent check. Choose a feed explicitly with --source when multiple histories exist. For metals use the exact source, middle dot separator and instrument as reported by the worker registry. The default is the provider with the earliest known observation. Never combine different feeds to fill a gap.

### Eligibility

- Each job fits one asset and horizon. Omitting --horizon runs 1, 3, 5 and 21 independently. Require 600 usable labelled rows after warm-up and gaps. Fit and calibration each need at least five examples of every class. These are engineering floors, not proof of statistical power.
- Use first-vintage daily closes available within 12 hours, weekdays excluding configured holidays. NSE uses IST and metals use UTC. Only exact USD per troy ounce spot closes qualify for metals. No monthly proxies, retail quotes or futures. Index levels are points and equity prices are INR. NSE bars from simulated providers are excluded.
- Forward price return in percent equals 100 × (future close / current close − 1). Reject incomplete paths. Raw prices exclude cash distributions. Known split and bonus sessions create gaps. Incomplete action archives or erroneous timestamps invalidate research. The 96-hour display cutoff is a coarse staleness limit. Verify the expected last session independently.
- The forecast origin is the latest eligible close's knowledge time. Replayed releases use observation, publication and availability clocks. Archive availability represents attested historical access. News also requires ingestion and a publication timestamp. Global changes, macro levels, flows, technical returns, 14-session gain share, trend, volatility regime, seasonality, rolling news, sentiment, geopolitical risk, published filings and metal-specific factors enter when available. Inspect coverage_by_feature. Sparse records can leave a price-only model.
- Sideways means an absolute move within the larger of 0.20 percentage points and half the trailing 20-session daily log-return standard deviation scaled by √h. The floor represents an illustrative friction allowance, not measured execution costs. Scaling widens the neutral zone in noisy periods. Realized volatility is the square root of summed squared daily log returns in percent, without annualization.

## Experiment protocol

1. Sort complete origins by information time. Within the first 70%, expand training from 40%, 50% and 60% of all labelled rows into successive 10% validation blocks. Purge any label ending on or after the next block starts, including the end of each validation block. No shuffling.
2. Refit nonconstant-column filtering, median imputation, missing indicators, scaling and up to 24 univariate F-ranked features within each fold. Compare tree depths 2 and 4 separately for Random Forest, XGBoost, LightGBM and CatBoost. Use inverse squared mean validation RMSE weights. Refit on the eligible first 70%.
3. Reserve the next 15% for multinomial logistic calibration using the ensemble return divided by the neutral band and log probabilities from the training-only logistic classifier. Round via largest remainders to 10,000 basis points. Fit conditional 10th and 90th return quantiles using gradient boosting on training data. Order bounds and widen them by the nonnegative 80th percentile of calibration misses. The 80% interval is a target. Serial dependence and regime shifts can impair coverage.
4. Fit zero-mean GARCH(1,1) to a continuous training tail of at least 250 sessions with sufficient variation. Update variance using each observed daily return and sum projected variances over the horizon. Fall back to trailing scaled volatility on insufficient data, failed convergence or nonstationarity.
5. Use the last 15% only for reporting and the predefined release check. Require lower return RMSE than zero return, historical mean, same-horizon momentum and linear regression, plus lower multiclass log loss than logistic regression and training class frequencies. Report Brier score, coverage and volatility RMSE. Failure suppresses numerical forecasts. Passing these comparisons does not establish profitability or reliable calibration. Overlapping horizons reduce effective sample size.
6. Report weighted tree SHAP contributions in percentage points, with positive and negative contributions relative to the model base. They explain estimates, without identifying causal effects. Global importance combines normalized native tree importances. No LSTM, GRU or Transformer evaluation until enough independent history and compute are available.

Each version hashes worker code, feature and label snapshot, asset, source, horizon and package metadata. The registry stores metrics, splits, weights, depths, features and any eligible output. Identical completed snapshots reuse their report. Fitted objects are ephemeral. Retain original inputs and pinned dependencies to reproduce results. A later snapshot can overlap the prior test window. Never tune against published test scores. Reserve a new prospective sample for Step 12 before making performance claims.

## Local tests

Install backend, test and machine_learning requirements together in a Python 3.12 virtual environment. Run `python -m pytest -q tests/test_training.py`. Database integration requires the disposable stack described in [development](DEVELOPMENT.md). Test-only nonlinear fixtures check both release and withholding. They provide no evidence about real instruments.
